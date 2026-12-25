"""What a flood may not do: send us more than we hold, or hold up everybody else."""
from agentkit.messages import Outbound
from agentkit.storage import db, outbox
from saathi.app import limits

from tests_panel import begin, browser, site  # noqa: F401


def test_too_much_is_refused(site, run):  # noqa: F811
    async def work():
        async def pieces():                              # no length is told beforehand
            for _ in range(10):
                yield b"x" * 1_000_000

        async with browser() as b:
            for body in (b"x" * (limits.MOST + 1), pieces()):
                assert (await b.post("/webhook/whatsapp", content=body)).status_code in (404, 413)
            assert (await b.post("/simulation/api/start", content=b"x" * (limits.MOST + 1))).status_code == 413
    run(work())


def test_past_a_number_of_warnings_they_wait_their_turn(site, run, monkeypatch):  # noqa: F811
    monkeypatch.setattr(outbox, "URGENT_AN_HOUR", 2)

    async def work():
        async with browser() as b:
            t = await begin(b)
        for n in range(4):
            async with db.tx(t) as c:
                await outbox.put(c, t, f"flood:{n}", [Outbound("web:nobody:x", "fire")], urgent=True)
        async with db.tx(t) as c:
            found = await db.rows(c, "select urgent from outbound where source like 'flood:%%' order by id")
        assert [r["urgent"] for r in found] == [True, True, False, False]
    run(work())
