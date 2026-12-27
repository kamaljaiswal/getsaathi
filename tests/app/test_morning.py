"""Reminders before a warranty or an AMC ends. Today is Monday, 28 December 2026; the hall AC's AMC ends on 4 January."""
from datetime import date, datetime

import pytest
from test_steps import Talk

from agentkit.messages import Outbound, Receipt
from agentkit.sarvam.scripted import ScriptedChat, ScriptedRouter
from agentkit.storage import db, outbox
from saathi.app import morning, steps, wiring, words

FIRST = "Hall AC: the AMC with CoolCare ends on 4 January, which is in 7 days. Shall I ask CoolCare to renew it?"
CHAT = [(r"renewed", ("cover_record", {"thing": "hall ac", "kind": "amc", "until": "1 year"})), (r"renew", ("cover_renew", {"words": "hall ac"})), (r"ac is", ("complaints_report", {"machine": "hall ac", "problem": "not cooling"}))]


@pytest.fixture(autouse=True)
def no_service(gym, run):
    """These are about cover; service reminders are in test_upkeep."""
    run(do(gym, "update service_plan set every = null, due = null"))


@pytest.fixture
def on(monkeypatch):
    """Sets the day."""
    def day(d):
        monkeypatch.setattr(db, "_fixed_today", d)
    return day


async def begin():
    return Talk(await wiring.build(lambda: ScriptedChat(rules=CHAT), ScriptedRouter(
        [(r"tuesday", "day"), (r"^(ok|thanks|hello)", "thanks"), (r"rupees|lunch", "other"), (r"renew", "records"), (r"ac is", "service")])))


async def wake(t, gym):
    before = len(t.sent)
    await morning.every_place(datetime(2026, 12, 28, 9))
    while await outbox.send_one({"console": t}, morning.lost):
        pass
    return [(m.to.split(":")[1], m.text) for m in t.sent[before:]]


async def do(gym, sql, *args):
    async with db.tx(gym) as c:
        await c.execute(sql, args or None)


async def heard(t, who, text):
    before = len(t.sent)
    await t.say(text, who)
    return {w: [m.text for m in t.sent[before:] if m.to == f"console:{w}"] for w in ("ravi", "suresh", "coolcare")}


def test_the_whole_renewal(gym, run):
    async def work():
        t = await begin()
        assert await wake(t, gym) == [("suresh", FIRST)] and t.sent[-1].buttons
        assert await wake(t, gym) == []                  # once only
        got = await heard(t, "suresh", "haan")
        assert got["coolcare"] == ["Hello CoolCare. This is from Pragati Gym. It is about Hall AC, main hall. The AMC with you ends on 4 January 2027. What would it cost to renew it for one more year?"]
        assert "I have asked CoolCare" in got["suresh"][0] and "photo of the new warranty card" in got["suresh"][0]
        got = await heard(t, "coolcare", "15000 rupees for 4 visits")
        assert got["suresh"] == ["CoolCare wrote about the AMC for Hall AC: \"15000 rupees for 4 visits\""] and not got["ravi"]
        got = await heard(t, "coolcare", "ok thanks")
        assert got["coolcare"] == ["Thank you."] and not got["suresh"]
    run(work())


def test_a_bare_yes_from_the_vendor_is_passed_on(gym, run):
    async def work():
        t = await begin()
        await wake(t, gym)
        await t.say("yes", "suresh")
        assert (await heard(t, "coolcare", "ok"))["suresh"] == ["CoolCare wrote about the AMC for Hall AC: \"ok\""]
    run(work())


def test_a_day_for_a_repair_is_still_a_day(gym, run):
    async def work():
        t = await begin()
        await t.say("hall ac is not cooling", "ravi")
        await t.say("yes", "ravi")
        await wake(t, gym)
        await t.say("yes", "suresh")
        assert "You will come on Tuesday" in (await heard(t, "coolcare", "tuesday"))["coolcare"][0]
    run(work())


def test_no_and_later(gym, run, on):
    async def work():
        t = await begin()
        await wake(t, gym)
        assert await t.say("baad mein", "suresh") == ["Okay. I will ask you again on 3 January."]
        on(date(2027, 1, 2))
        assert await wake(t, gym) == []
        on(date(2027, 1, 3))
        [(_, asked)] = await wake(t, gym)
        assert "ends tomorrow" in asked
        assert await t.say("no", "suresh") == ["Okay, I will not remind you of it again."]
        on(date(2027, 1, 4))
        assert await wake(t, gym) == []
    run(work())


def test_no_means_no_at_every_step(gym, run, on):
    async def work():
        t = await begin()
        on(date(2026, 12, 6))
        [(_, asked)] = await wake(t, gym)
        assert "in 29 days" in asked
        await t.say("no", "suresh")
        for d in (date(2026, 12, 28), date(2027, 1, 3)):
            on(d)
            assert await wake(t, gym) == []
    run(work())


def test_asked_but_not_renewed_is_asked_again(gym, run, on):
    async def work():
        t = await begin()
        on(date(2026, 12, 6))
        await wake(t, gym)
        await t.say("yes", "suresh")
        on(date(2026, 12, 28))
        [(_, again)] = await wake(t, gym)
        assert "I asked CoolCare on 6 December, and no new paper is on record. Shall I ask CoolCare again to renew it?" in again
    run(work())


@pytest.mark.parametrize("days", [365, 100])
def test_what_is_renewed_already_needs_no_reminder(gym, run, days):
    async def work():
        t = await begin()
        await do(gym, "insert into contract (tenant, asset, vendor, kind, ends, covers_rest) select tenant, asset, (select id from vendor where name = 'FitWorld'), kind,"
                      " ends + %s, true from contract where kind = 'amc'", days)
        assert await wake(t, gym) == []
    run(work())


def test_renewed_while_the_question_was_open(gym, run):
    async def work():
        t = await begin()
        await wake(t, gym)
        await do(gym, "insert into contract (tenant, asset, vendor, kind, ends, covers_rest) select tenant, asset, vendor, kind, ends + 365, true from contract where kind = 'amc'")
        got = await heard(t, "suresh", "yes")
        assert got["suresh"] == ["Nothing to do: Hall AC is covered until 4 January 2028."] and not got["coolcare"]
    run(work())


def test_a_warranty_that_ends(gym, run, on):
    async def work():
        t = await begin()
        await do(gym, "update contract set ends = %s where kind = 'warranty' and asset = (select id from asset where tag = 'T3')", date(2026, 12, 30))
        [(_, asked)] = await wake(t, gym)                # the soonest first, and only one
        assert asked.startswith("Treadmill 3: the warranty with FitWorld ends on 30 December, which is in 2 days. Until then repairs are covered")
        assert "what an AMC would cost after that?" in asked
        got = await heard(t, "suresh", "no")
        assert [text for _, text in await wake(t, gym)] == [FIRST] and got
    run(work())


def test_a_vendor_we_may_not_write_to(gym, run):
    async def work():
        t = await begin()
        await do(gym, "update vendor set messages_ok_at = null where name = 'CoolCare'")
        [(_, asked)] = await wake(t, gym)
        assert "CoolCare gets no messages from me. Will you call them to renew it?" in asked
        got = await heard(t, "suresh", "yes")
        assert got["suresh"][0].startswith("Good. When it is renewed") and not got["coolcare"]
    run(work())


def test_two_managers_and_the_first_yes(gym, run):
    async def work():
        t = await begin()
        await do(gym, "insert into person (tenant, name, role, address, language) values (%s, 'Meena', 'manager', 'console:meena', 'en')", gym)
        assert {w for w, _ in await wake(t, gym)} == {"suresh", "meena"}
        await t.say("yes", "meena")
        got = await heard(t, "suresh", "yes")
        assert await wake(t, gym) == []
        assert got["suresh"] == ["Meena has already answered about CoolCare's AMC for Hall AC."] and not got["coolcare"]
    run(work())


def test_nobody_is_disturbed_at_night_or_in_the_middle_of_something(gym, run):
    async def work():
        t = await begin()
        await morning.every_place(datetime(2026, 12, 28, 6))
        assert not await outbox.send_one({"console": t})
        await t.say("hall ac is not cooling", "suresh")
        assert await wake(t, gym) == []
        await t.say("no", "suresh")
        assert await wake(t, gym) == [("suresh", FIRST)]
    run(work())


def test_what_did_not_arrive_is_asked_when_they_write(gym, run, on):
    async def work():
        t = await begin()
        send = t.send

        async def refuse(m, ref):
            return Receipt("failed", error="131047")
        t.send = refuse
        await wake(t, gym)
        t.send = send
        await do(gym, "update draft set created_at = now() - interval '2 days'")
        assert (await t.say("hello", "suresh"))[-1] == FIRST
        assert (await heard(t, "suresh", "yes"))["coolcare"]
    run(work())


def test_the_vendor_did_not_get_it(gym, run):
    async def work():
        t = await begin()
        await wake(t, gym)
        await t.say("yes", "suresh")
        async with db.tx(gym) as c:
            k = (await db.one(c, "select id from contract where kind = 'amc'"))["id"]
            [told] = await morning.lost(c, Outbound("console:coolcare", "Hello", about={"renewal": k}), True)
        assert told.to == "console:suresh" and told.text == "CoolCare did not get my message about the AMC for Hall AC. Please call them."
    run(work())


def test_a_manager_may_want_it_now(gym, run):
    async def work():
        t = await begin()
        assert await t.say("ask them to renew the hall ac amc", "suresh") == [FIRST]
        assert (await heard(t, "suresh", "yes"))["coolcare"]
        assert await wake(t, gym) == []                  # it is dealt with
    run(work())


@pytest.mark.parametrize("text, is_later", [("later", True), ("not now", True), ("abhi nahi", True), ("baad mein dekhte hain", True), ("eega beda", True), ("ಆಮೇಲೆ", True),
                                            ("no", False), ("nahi", False), ("yes", False), ("how much later?", False)])
def test_later_is_not_no(text, is_later):
    assert words.later(text) == is_later


def test_renewed_already_is_an_answer(gym, run):
    async def work():
        t = await begin()
        await wake(t, gym)
        got = await t.say("it is renewed for 1 year", "suresh")
        assert "left out" in got[-1] and not any("Shall I ask" in g for g in got)
        assert "from 5 January 2027 until 4 January 2028" in (await t.say("no", "suresh"))[-1]
        await t.say("yes", "suresh")
        assert await wake(t, gym) == []
    run(work())


def test_the_reminder_is_not_repeated_under_every_answer(gym, run):
    async def work():
        t = await begin()
        await wake(t, gym)
        got = (await heard(t, "suresh", "what is for lunch"))["suresh"]
        assert got and FIRST not in got
        got = await heard(t, "suresh", "yes")            # it may have been a yes to something else: asked again first
        assert not got["coolcare"] and got["suresh"] == [FIRST]
    run(work())


def test_a_fault_reported_over_a_reminder_shows_what_comes_first(gym, run):
    async def work():
        t = await begin()
        await wake(t, gym)
        got = (await heard(t, "suresh", "hall ac is not cooling"))["suresh"]
        assert steps.NEXT in got[0] and got[-1] == FIRST
    run(work())
