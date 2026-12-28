"""What a person gets back, with the real tables and tools and a scripted model."""
from itertools import count

import pytest

from agentkit import memory as kept
from agentkit.mcp import policy
from agentkit.messages import Inbound, Outbound, Receipt
from agentkit.sarvam.scripted import ScriptedChat, ScriptedRouter
from agentkit.storage import db, inbox, outbox
from saathi.app import answers, questions, steps, wiring
from saathi.app.settings import settings
from saathi.modules import complaints

ROUTES = [(r"^no wait|^yes but", "correction"), (r"broken|cooling|starting|sparks|kharab", "service"), (r"warranty|amc|where|safe", "general"), (r"^(hello|good)", "greeting"), (r"cricket", "off_topic")]
CHAT = [(r"no wait.*hall|yes but.*hall", ("complaints_report", {"machine": "hall ac", "problem": ""})),
        (r"also.*hall ac", ("complaints_report", {"machine": "hall ac", "problem": "not starting"})),
        (r"t3 is not starting|sparks", ("complaints_report", {"machine": "T3", "problem": "not starting"})),
        (r"hall ac is (broken|not cooling)", ("complaints_report", {"machine": "hall ac", "problem": "not cooling"})),
        (r"amc", ("cover_check", {"words": "hall ac"})), (r"warranty", ("desk_pass_on", {"to": "service"})),
        (r"kharab", ("desk_pass_on", {"to": "general"})),
        (r"where.*lie", "I have reported it to FitWorld."), (r"where.*fine", "Yes, it is safe to use."), (r"where", "By the door.")]


class Talk:
    """Handles messages as the worker does, and keeps what was put in the queue for each person."""

    def __init__(self, app):
        self.app, self.ids, self.sent = app, count(1), []

    async def say(self, text, who="ravi", kind="text", id=None):
        """What this message brought to its sender."""
        before = len(self.sent)
        await self.app.receive(Inbound(id or f"m{next(self.ids)}", f"console:{who}", kind, text))
        while await inbox.run_one(self.app.handle):
            pass
        while await outbox.send_one({"console": self}):
            pass
        return [m.text for m in self.sent[before:] if m.to == f"console:{who}"]

    async def send(self, m, ref):
        self.sent.append(m)
        return Receipt("accepted", ref)


async def talk(memory=None, chat=CHAT):
    return Talk(await wiring.build(lambda: ScriptedChat(rules=chat), ScriptedRouter(ROUTES), memory))


async def saved(tenant):
    async with db.tx(tenant) as c:
        return await db.rows(c, "select * from complaint order by id")


async def draft_id(tenant):
    async with db.tx(tenant) as c:
        return "{id}.{version}".format(**await db.one(c, "select id, version from draft where state = 'open'"))


def test_danger_is_warned_of_first_and_managers_are_told(gym, run):
    async def work():
        t = await talk()
        got = await t.say("sparks from T3")
        assert got[0] == steps.WARNING and "Treadmill 3" in got[1] and got[1].endswith("?")
        [alarm] = [m.text for m in t.sent if m.to == "console:suresh"]
        assert "Ravi" in alarm and "sparks from T3" in alarm
    run(work())


def test_is_it_safe_is_never_a_yes(gym, run):
    async def work():
        t = await talk()
        assert await t.say("is it safe?") == [steps.NOT_SAFE]
        assert await t.say("where is it, fine?") == [steps.NOT_SAFE]
    run(work())


def test_greeting_and_off_topic(gym, run):
    async def work():
        t = await talk()
        assert "Hello Ravi" in (await t.say("hello"))[0]
        assert await t.say("who won the cricket") == [steps.OFF_TOPIC]
        await t.say("T3 is not starting")
        got = await t.say("hello")
        assert "waiting" in got[0] and "Treadmill 3" in got[1]
    run(work())


def test_a_tap_counts_only_for_the_open_question(gym, run):
    async def work():
        t = await talk()
        await t.say("T3 is not starting")
        n = await draft_id(gym)
        got = await t.say("yes:999.1", kind="tap")
        assert got[0] == answers.STALE_NEXT and "Treadmill 3" in got[1] and not await saved(gym)
        await t.say(f"yes:{n}", kind="tap")
        assert len(await saved(gym)) == 1
        assert await t.say(f"yes:{n}", kind="tap") == [answers.STALE]
        assert len(await saved(gym)) == 1
    run(work())


def test_yes_but_is_not_a_yes(gym, run):
    async def work():
        t = await talk()
        await t.say("T3 is not starting")
        got = await t.say("yes but the hall one")
        assert not await saved(gym) and "Hall AC: not starting" in got[-1]
        await t.say("👍")
        assert len(await saved(gym)) == 1
    run(work())


def test_after_a_correction_the_yes_is_for_the_right_machine(gym, run):
    async def work():
        t = await talk()
        await t.say("T3 is not starting")
        got = await t.say("no wait, not T3, it is the hall ac")
        assert steps.CHANGED in got and "Hall AC" in got[-1] and "Treadmill" not in " ".join(got)
        await t.say("yes")
        [one] = await saved(gym)
        assert one["problem"] == "not starting" and "to console:fitworld" not in [f"to {m.to}" for m in t.sent]
        assert await t.say("yes") == [steps.NOTHING] and len(await saved(gym)) == 1
    run(work())


def test_one_more_machine_waits_its_turn(gym, run):
    async def work():
        t = await talk()
        await t.say("T3 is not starting")
        got = await t.say("also the hall ac is broken")
        assert got[0] == steps.NEXT and "Treadmill 3" in got[-1] and steps.CHANGED not in got
        got = await t.say("yes")
        assert "Hall AC" in got[-1] and len(await saved(gym)) == 1
    run(work())


def test_the_model_cannot_claim_what_did_not_happen(gym, run):
    async def work():
        assert await (await talk()).say("where is the lie") == [steps.NOT_DONE]
    run(work())


def test_a_message_goes_to_another_desk_once_at_most(gym, run):
    async def work():
        assert await (await talk()).say("kharab warranty") == [steps.UNCLEAR]
    run(work())


def test_a_failure_says_so_and_keeps_the_draft(gym, run):
    async def work():
        t = await talk()
        await t.say("T3 is not starting")
        t.app.agents["general"].model = lambda name: 1 / 0
        got = await t.say("where is T2")
        assert got[0] == steps.RESEND and "Treadmill 3" in got[1]
        await t.say("yes")
        assert len(await saved(gym)) == 1
    run(work())


def test_nothing_to_read(gym, run):
    async def work():
        assert await (await talk()).say("", kind="other") == [steps.UNCLEAR]
    run(work())


def test_the_same_message_again_does_not_answer_its_own_question(gym, run):
    async def work():
        t = await talk()
        m = Inbound("same", "console:ravi", "text", "T3 is not starting")
        first, again = await t.app.handle(m), await t.app.handle(m)
        assert [o.text for o in first] == [o.text for o in again]
        async with db.tx(gym) as c:
            assert len(await db.rows(c, "select * from draft")) == 1
    run(work())


def test_a_vendor_and_a_stranger(gym, run):
    async def work():
        t = await talk()
        assert await t.say("T3 is not starting", who="fitworld")
        assert await t.say("T3 is not starting", who="nobody") == [steps.STRANGER]
    run(work())


def test_the_language_is_kept(gym, run):
    async def work():
        from saathi.modules import people
        t = await talk()
        for text, code in (("T3 chalu nahi ho raha hai", "hi"), ("ok", "hi"), ("where is T3", "en")):
            await t.say(text)
            assert (await people.at("console:ravi")).language == code
        me = await people.at("console:suresh")
        turn = steps.Turn(steps.replace(me, said="T3 kharab hai", own_letters=False), None, facts=["T3: a\nb"])
        header = t.app.header(turn, "T3")
        assert "Hindi, written in English letters" in header and "\n" not in header
    run(work())


def test_the_log_says_what_happened_but_not_the_words(gym, run):
    async def work():
        await (await talk()).say("is the hall ac under amc?")
        async with db.tx(gym) as c:
            row = await db.one(c, "select detail from activity where kind = 'turn'")
        d = row["detail"]
        assert d["intent"] == "general" and d["path"][-2:] == ["general", "reply"] and d["tools"][0]["tool"] == "cover_check"
        assert "hall" not in str(row) and d["ms"] >= 0
    run(work())


@pytest.fixture
def tables(gym):
    kept.setup(settings().owner_url)
    kept.setup(settings().owner_url)                    # a second start changes nothing


def test_a_conversation_survives_a_restart_as_one_checkpoint(gym, tables, run):
    async def work():
        async with kept.saver(settings().app_url) as memory:
            await (await talk(memory)).say("where is T3")
        async with kept.saver(settings().app_url) as memory:
            t = await talk(memory)
            t.ids = count(10)
            await t.say("where is T2")
            [thread] = {c.config["configurable"]["thread_id"] async for c in memory.alist(None)}
            [one] = [c async for c in memory.alist({"configurable": {"thread_id": thread}})]
            assert thread.startswith(f"{gym}:")
            assert [m.text for m in one.checkpoint["channel_values"]["messages"]] == ["where is T3", "By the door.", "where is T2", "By the door."]
            await kept.forget(memory, thread)
            assert not [c async for c in memory.alist(None)]
    run(work())


# Found by a second pair of eyes: ways to get a yes that nobody gave.

async def both(t, *texts, kind="text"):
    """Two messages that arrive before either is answered."""
    before = len(t.sent)
    for text in texts:
        await inbox.add(Inbound(f"m{next(t.ids)}", "console:ravi", kind, text))
    while await inbox.run_one(t.app.handle):
        pass
    while await outbox.send_one({"console": t}):
        pass
    return [m.to for m in t.sent[before:]]


def test_a_yes_is_only_for_a_question_they_were_sent(gym, run):
    async def work():
        t = await talk()
        await t.say("T3 is not starting")
        await t.say("also the hall ac is not cooling")
        assert "console:coolcare" not in await both(t, "yes", "yes") and len(await saved(gym)) == 1
        assert "Hall AC" in t.sent[-1].text
        await t.say("yes")
        assert len(await saved(gym)) == 2
    run(work())


def test_a_yes_to_a_question_that_expired_does_not_agree_to_the_next(gym, run):
    async def work():
        t = await talk()
        await t.say("T3 is not starting")
        await t.say("also the hall ac is not cooling")
        async with db.tx(gym) as c:
            await c.execute("update draft set created_at = now() - interval '25 hours' where state = 'open'")
        got = await t.say("yes")
        assert not await saved(gym) and "Hall AC" in got[-1]
    run(work())


def test_an_old_button_does_not_agree_to_a_new_summary(gym, run):
    async def work():
        t = await talk()
        await t.say("T3 is not starting")
        old = f"yes:{await draft_id(gym)}"
        async with db.tx(gym) as c:
            await c.execute("update contract set vendor = (select id from vendor where name = 'CoolCare')")
        await both(t, old, old, kind="tap")
        assert not await saved(gym) and "CoolCare" in t.sent[-1].text
    run(work())


@pytest.mark.parametrize("text", ["sure?", "ok?", "sahi hai?", "tell them now?", "no?"])
def test_a_question_is_not_a_yes_or_a_no(gym, run, text):
    async def work():
        t = await talk()
        await t.say("T3 is not starting")
        got = await t.say(text)
        assert not await saved(gym) and "Treadmill 3" in got[-1]
    run(work())


def test_the_same_message_handled_twice_makes_one_draft(gym, run):
    async def work():
        t = await talk()
        await t.say("T3 is not starting")
        for _ in range(2):
            await t.app.handle(Inbound("x", "console:ravi", "text", "also the hall ac is not cooling"))
        async with db.tx(gym) as c:
            assert len(await db.rows(c, "select 1 from draft")) == 2
    run(work())


def test_danger_is_warned_of_while_older_messages_wait(gym, run):
    async def work():
        t = await talk()
        await inbox.add(Inbound("a", "console:ravi", "text", "where is T2"))      # not answered yet
        async with db.tx() as c:
            await outbox.put(c, gym, "old", [Outbound("console:ravi", "an older reply")])
        await t.app.receive(Inbound("b", "console:ravi", "text", "T3 is on fire"))
        await outbox.send_one({"console": t})
        await outbox.send_one({"console": t})
        assert {(m.to, "stop using" in m.text) for m in t.sent} == {("console:ravi", True), ("console:suresh", True)}
        while await inbox.run_one(t.app.handle):
            pass
        while await outbox.send_one({"console": t}):
            pass
        assert [m.text for m in t.sent].count(steps.WARNING) == 1
    run(work())


def test_the_model_sees_a_danger_that_the_words_miss(gym, run):
    async def work():
        t = Talk(await wiring.build(lambda: ScriptedChat(rules=CHAT), ScriptedRouter([(r"funny", "danger"), *ROUTES])))
        assert (await t.say("where is the funny smell from"))[0] == steps.WARNING
    run(work())


def test_when_the_vendor_did_not_get_it_everybody_who_was_told_so_hears_of_it(gym, run):
    async def work():
        t = await talk()
        await t.say("T3 is not starting")
        async def send(m, ref):
            t.sent.append(m)
            return Receipt("failed") if "fitworld" in m.to else Receipt("accepted")
        t.send = send
        await t.app.receive(Inbound("y", "console:ravi", "text", "yes"))
        await inbox.run_one(t.app.handle)
        while await outbox.send_one({"console": t}, complaints.not_told):
            pass
        assert {m.to for m in t.sent if "did not get my message about Treadmill 3" in m.text} == {"console:ravi", "console:suresh"}
        [one] = await saved(gym)
        assert one["status"] == "open" and one["told_at"] is None
        t.send = Talk.send.__get__(t)
        assert "Shall I try again?" in (await t.say("T3 is not starting"))[-1]
        await t.say("yes")
        assert "Treadmill 3" in next(m.text for m in reversed(t.sent) if "fitworld" in m.to) and (await saved(gym))[0]["status"] == "told"
    run(work())


def test_a_correction_is_not_the_answer_to_what_is_wrong(gym, run):
    async def work():
        chat = [(r"^T3 kharab", ("complaints_report", {"machine": "T3", "problem": ""})), *CHAT]
        for text in ("no wait, not T3, it is the hall ac", "I don't know", "forget it"):
            t = Talk(await wiring.build(lambda: ScriptedChat(rules=chat), ScriptedRouter([(r"^T3", "service"), *ROUTES])))
            t.ids = count(100 * len(text))
            assert "What is wrong with Treadmill 3" in (await t.say("T3 kharab hai"))[-1]
            assert text not in " ".join(await t.say(text))
            await t.say("no")
        assert not await saved(gym)
    run(work())


def test_ok_to_an_alarm_is_not_a_yes_to_an_older_question(gym, run):
    async def work():
        t = await talk()
        await t.say("the hall ac is not cooling", who="suresh")
        await t.say("T3 is on fire")
        got = await t.say("ok", who="suresh")
        assert not await saved(gym) and len(got) == 1 and "Hall AC" in got[0]
        await t.say("ok", who="suresh")
        assert len(await saved(gym)) == 1
    run(work())


def test_a_danger_told_as_an_answer_is_warned_of(gym, run):
    async def work():
        chat = [(r"^T3 kharab", ("complaints_report", {"machine": "T3", "problem": ""})), *CHAT]
        t = Talk(await wiring.build(lambda: ScriptedChat(rules=chat), ScriptedRouter([(r"red hot", "danger"), (r"^T3", "service")])))
        await t.say("T3 kharab hai")
        assert (await t.say("motor is red hot inside"))[0] == steps.WARNING
        assert any("red hot" in m.text for m in t.sent if m.to == "console:suresh")
    run(work())


def test_two_of_the_same_kind_in_one_message_are_two_reports(gym, run):
    async def work():
        from agentkit.identity import current_caller
        from saathi.modules import people
        t = await talk()
        me, seen = await people.at("console:ravi"), []
        policy.calls.set(seen)
        from dataclasses import replace
        from fastmcp import Client
        current_caller.set(replace(me, turn="z", said="two treadmills are not starting", tools=frozenset({"complaints_report"})))
        async with Client(t.app.registry) as client:
            for _ in range(2):
                await client.call_tool("complaints_report", {"machine": "treadmill", "problem": "not starting"})
        async with db.tx(gym) as c:
            assert [r["state"] for r in await db.rows(c, "select state from draft order by id")] == ["open", "queued"]
    run(work())


def test_two_machines_in_one_message_are_two_reports(gym, run):
    async def work():
        t = await talk(chat=[(r"both", ("complaints_report", {"machine": "T3", "problem": "stopped"}))])
        t.app.router.rules = [("both", "service")]
        assert (await t.say("T1 and T3 both stopped"))[-1].startswith("Treadmill 3: stopped.")
    run(work())


def test_in_doubt_an_open_report_is_kept():
    assert questions.about_draft({"correction": 0.45, "another": 0.43, "other": 0.12}) == "another"
    assert questions.about_draft({"correction": 0.47, "another": 0.12, "other": 0.41}) == "correction"
    assert questions.about_draft({"correction": 0.1, "another": 0.1, "other": 0.8}) == "other"


def test_a_warning_is_in_the_letters_they_write_in(gym, run):
    async def work():
        from saathi.modules import people
        t = await talk()
        await t.app.receive(Inbound("d1", "console:ravi", "text", "treadmill 2 se smoke aa raha hai"))
        me = await people.at("console:ravi")
        assert (me.language, me.own_letters) == ("hi", False)
    run(work())


@pytest.mark.parametrize("words", ["T2, not T3", "T3 nahi, T2", "yes but the treadmill in the middle"])
def test_a_short_correction_that_the_router_misses(gym, run, words):
    async def work():
        chat = [(r"middle", ("complaints_report", {"machine": "treadmill in the middle", "problem": ""})),
                (r"T2", ("complaints_report", {"machine": "T2", "problem": ""})), *CHAT]
        t = Talk(await wiring.build(lambda: ScriptedChat(rules=chat), ScriptedRouter(ROUTES[1:])))    # no "correction"
        await t.say("T3 is not starting")
        got = await t.say(words)
        assert steps.CHANGED in got and "Treadmill 2" in got[-1] and "Treadmill 3" not in " ".join(got)
    run(work())


@pytest.mark.parametrize("words", ["T2, not T3", "T3 nahi, T2"])
def test_a_correction_of_something_else_drops_nothing(gym, run, words):
    async def work():
        chat = [(r"T2", ("complaints_report", {"machine": "T2", "problem": ""})), *CHAT]
        t = Talk(await wiring.build(lambda: ScriptedChat(rules=chat), ScriptedRouter(ROUTES[1:])))
        await t.say("the hall ac is not cooling")
        got = await t.say(words)
        assert "asking about Hall AC, not Treadmill 3" in got[0] and got[-1].startswith("Hall AC") and steps.CHANGED not in got
        await t.say("yes")
        assert [c["problem"] for c in await saved(gym)] == ["not cooling"]
    run(work())


@pytest.mark.parametrize("words", ["T2 is not starting", "where is T2, not T3?", "T2 also, not only T3 sparks",
                                   "yes but one more is broken", "yes but tell them it is urgent"])
def test_what_is_not_a_correction_by_code(gym, run, words):
    async def work():
        t = await talk()
        await t.say("T3 is not starting")
        assert steps.CHANGED not in await t.say(words)
    run(work())


def test_it_works_is_never_just_agreed_with(gym, run):
    async def work():
        t = await talk(chat=[(r"t3 is not starting", ("complaints_report", {"machine": "T3", "problem": "not starting"})),
                             (r"theek chal", "Fine, Treadmill 3 is working now.")])
        await t.say("T3 is not starting")
        await t.say("yes")
        got = await t.say("theek chal raha hai", "suresh")
        assert steps.NOT_CLOSED in got and not any("working now" in m for m in got)
        assert [c["status"] for c in await saved(gym)] != ["closed"]
    run(work())


def test_what_is_open_is_told_however_old_it_is(gym, run):
    async def work():
        t = await talk()
        for text in ("T3 is not starting", "yes"):
            await t.say(text)
        async with db.tx(gym) as c:
            await c.execute("insert into complaint (tenant, asset, problem, raised_by, status, closed_at) select tenant, asset, 'mended', raised_by, 'closed', now() from complaint, generate_series(1, 12)")
        assert "Not closed yet: Treadmill 3: not starting (told)." in (await t.say("hello"))[0]
        async with db.tx(gym) as c:
            await c.execute("insert into complaint (tenant, asset, problem, raised_by, status) select tenant, asset, 'loose', raised_by, 'open' from complaint where status = 'told' union all"
                            " select tenant, asset, 'noisy', raised_by, 'open' from (select * from complaint where status = 'closed' limit 6) x")
        assert (await t.say("hello"))[0].endswith("; and 3 more.")
    run(work())
