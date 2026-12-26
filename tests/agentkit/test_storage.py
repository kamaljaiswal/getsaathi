"""The queues, the tables and the walls between tenants, on a real database."""
import asyncio
from datetime import date, timedelta
from pathlib import Path

import psycopg
import pytest

from agentkit.messages import Button, Inbound, Outbound, Receipt
from agentkit.storage import db, inbox, outbox, schema
from saathi.app import sample
from saathi.app.settings import settings

GYM = Path(__file__).parents[2] / "sample" / "gym.yaml"


def text(id: str, who: str = "console:ravi") -> Inbound:
    return Inbound(id, who, "text", f"words of {id}")


async def echo(m: Inbound) -> list[Outbound]:
    return [Outbound(m.sender, f"re {m.id}")]


async def replies(source: str) -> list[str]:
    async with db.tx() as c:
        return [r["body"]["text"] for r in await db.rows(c, "select body from outbound where source = %s order by n", source)]


async def reset_due() -> None:
    async with db.tx() as c:
        await c.execute("update outbound set next_try_at = now()")


class Channel:
    def __init__(self, *receipts):
        self.receipts, self.got = list(receipts), []

    async def send(self, m, ref):
        self.got.append(m)
        r = self.receipts.pop(0) if self.receipts else Receipt("accepted", ref)
        if isinstance(r, Exception):
            raise r
        return r


def test_a_tenant_sees_and_changes_only_its_own(gym, run):
    other = sample.load(settings().owner_url, GYM, prefix="other")

    async def work():
        for mine in (gym, other):
            async with db.tx(mine) as c:
                for table in ("person", "vendor", "asset", "contract"):
                    assert {r["tenant"] for r in await db.rows(c, f"select tenant from {table}")} == {mine}
                assert [r["id"] for r in await db.rows(c, "select id from tenant")] == [mine]
        async with db.tx() as c:
            assert not await db.rows(c, "select 1 from person")
        async with db.tx(gym) as c:
            assert (await c.execute("update asset set name = 'x' where tenant = %s", (other,))).rowcount == 0
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            async with db.tx(gym) as c:
                await c.execute("insert into asset (tenant, tag, name) values (%s, 'X', 'x')", (other,))
    run(work())


def test_the_tenant_does_not_stay_on_a_used_connection(gym, run):
    async def work():
        for _ in range(3):
            async with db.tx(gym) as c:
                assert await db.rows(c, "select 1 from person")
            async with db.tx() as c:
                assert not await db.rows(c, "select 1 from person")
    run(work())


def test_apply_again_changes_nothing(gym, run):
    from saathi.app.wiring import MODULES
    cfg = settings()
    schema.apply(cfg.owner_url, cfg.app_password, MODULES)

    async def work():
        async with db.tx(gym) as c:
            assert len(await db.rows(c, "select 1 from person")) == 2
    run(work())


def test_today_is_the_tenants_day(gym, run):
    async def work():
        async with db.tx(gym) as c:
            assert await db.today(c) == date(2026, 12, 28)
            db.configure(settings().app_url)
            assert abs(await db.today(c) - date.today()) <= timedelta(days=1)
    run(work())


def test_a_message_seen_before_is_not_added(gym, run):
    async def work():
        assert await inbox.idle()
        assert await inbox.add(text("a")) and not await inbox.add(text("a"))
        assert not await inbox.idle()
        assert await inbox.run_one(echo) and not await inbox.run_one(echo)
        assert await inbox.idle() and await replies("a") == ["re a"]
    run(work())


def test_one_sender_in_order_and_others_meanwhile(gym, run):
    async def work():
        for id, who in (("r1", "console:ravi"), ("r2", "console:ravi"), ("s1", "console:suresh"), ("r3", "console:ravi")):
            await inbox.add(text(id, who))
        go, began, ended = asyncio.Event(), [], []

        async def slow(m):
            began.append(m.id)
            if m.id == "r1":
                await go.wait()
            ended.append(m.id)
            return []

        first = asyncio.create_task(inbox.run_one(slow))
        while not began:
            await asyncio.sleep(0.01)
        assert await inbox.run_one(slow)             # suresh does not wait for ravi
        assert not await inbox.run_one(slow)         # ravi's second waits for his first
        assert began == ["r1", "s1"] and not await inbox.idle()
        go.set()
        await first

        async def worker():
            while await inbox.run_one(slow):
                pass
        await asyncio.gather(*(worker() for _ in range(4)))
        while await inbox.run_one(slow):
            pass
        assert [x for x in ended if x[0] == "r"] == ["r1", "r2", "r3"] and await inbox.idle()
    run(work())


def test_a_stop_after_the_replies_were_saved_does_not_repeat_them(gym, run):
    async def work():
        await inbox.add(text("a"))
        async with db.tx(gym) as c:
            await outbox.put(c, gym, "a", [Outbound("console:ravi", "Done.")])

        async def never(m):
            raise AssertionError("handled twice")
        assert await inbox.run_one(never) and await inbox.idle()
        assert await replies("a") == ["Done."]
    run(work())


def test_a_stop_in_the_middle_leaves_the_message_waiting(gym, run):
    async def work():
        await inbox.add(text("a"))

        async def forever(m):
            await asyncio.sleep(60)
        job = asyncio.create_task(inbox.run_one(forever))
        await asyncio.sleep(0.2)
        job.cancel()
        await asyncio.gather(job, return_exceptions=True)
        assert await inbox.run_one(echo) and await replies("a") == ["re a"]
    run(work())


def test_three_failures_and_then_we_say_so(gym, run):
    async def work():
        await inbox.add(text("a"))
        await inbox.add(text("b"))
        tried = []

        async def broken(m):
            tried.append(m.id)
            raise ValueError("no")
        for _ in range(3):
            assert await inbox.run_one(broken)
        assert tried == ["a"] * 3 and await replies("a") == [inbox.SORRY]
        assert await inbox.run_one(echo) and await replies("b") == ["re b"]
    run(work())


def test_a_failure_after_saving_does_not_ask_to_send_again(gym, run):
    async def work():
        await inbox.add(text("a"))

        async def saves_then_fails(m):
            async with db.tx(gym) as c:
                await outbox.put(c, gym, m.id, [Outbound(m.sender, "Done.")])
            raise ValueError("no")
        assert await inbox.run_one(saves_then_fails) and await inbox.idle()
        assert await replies("a") == ["Done."]
    run(work())


def test_numbers_follow_and_nothing_is_lost_on_the_way(gym, run):
    async def work():
        full = Outbound("console:ravi", "ಸರಿ", False, (Button("yes:1", "Yes"),), {"draft": 1})
        async with db.tx(gym) as c:
            await outbox.put(c, gym, "a", [full])
            await outbox.put(c, None, "a", [Outbound("console:ravi", "two"), Outbound("console:ravi", "three")])
            assert await outbox.last_about(c, "console:ravi") == {"draft": 1}
            assert await outbox.last_about(c, "console:suresh") == {}
        channel = Channel()
        while await outbox.send_one({"console": channel}):
            pass
        assert channel.got[0] == full and [m.text for m in channel.got] == ["ಸರಿ", "two", "three"]
    run(work())


def test_try_again_keeps_the_order_and_a_doubt_is_never_sent_twice(gym, run):
    async def work():
        async with db.tx() as c:
            await outbox.put(c, None, "a", [Outbound("console:ravi", "1"), Outbound("console:ravi", "2"), Outbound("console:suresh", "3")])
            await outbox.put(c, None, "b", [Outbound("web:x", "elsewhere")])
        channel = Channel(Receipt("retry", error="busy"))
        while await outbox.send_one({"console": channel}):
            pass
        assert [m.text for m in channel.got] == ["1", "3"]       # 2 waits behind 1; nobody took web:x
        await reset_due()
        channel.receipts = [ConnectionError("cut off")]
        while await outbox.send_one({"console": channel}):
            pass
        assert [m.text for m in channel.got] == ["1", "3", "1", "2"]
        async with db.tx() as c:
            states = [r["state"] for r in await db.rows(c, "select state from outbound order by id")]
        assert states == ["unknown", "accepted", "accepted", "queued"]
    run(work())


def test_it_gives_up_after_some_tries(gym, run):
    async def work():
        async with db.tx() as c:
            await outbox.put(c, None, "a", [Outbound("console:ravi", "1")])
        channel = Channel(*[Receipt("retry")] * 9)
        while await outbox.send_one({"console": channel}):
            await reset_due()
        assert len(channel.got) == outbox.TRIES
    run(work())


def test_real_people_go_before_visitors(gym, run):
    async def work():
        for id, who in (("v1", "web:x:ravi"), ("v2", "web:y:ravi"), ("r1", "whatsapp:real")):
            await inbox.add(text(id, who))
        order = []

        async def handle(m):
            order.append(m.id)
            return [Outbound(m.sender, m.id)]
        assert await inbox.run_one(handle, real=True) and not await inbox.run_one(handle, real=True)      # this one never takes a visitor's
        assert order == ["r1"]
        await inbox.add(text("r2", "whatsapp:real"))
        while await inbox.run_one(handle):
            pass
        assert order == ["r1", "r2", "v1", "v2"]
        async with db.tx() as c:
            await outbox.put(c, None, "later", [Outbound("web:z", "visitor"), Outbound("whatsapp:other", "real")])
        channel = Channel()
        while await outbox.send_one({"web": channel, "whatsapp": channel}):
            pass
        assert [m.to.split(":")[0] for m in channel.got] == ["whatsapp"] * 3 + ["web"] * 3
    run(work())
