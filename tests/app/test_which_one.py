"""Which thing is meant: its ID always decides, its company and model help, where it is kept is never asked, and nobody is asked twice."""
import pytest
from test_steps import talk

from agentkit.module import Ask
from agentkit.storage import db
from saathi.app.voice import spoken
from saathi.modules import assets
from saathi.modules.assets import saying
from saathi.modules.assets.rules import Asset

RUNS = [Asset(1, "T1", "Treadmill 1", "by the window", model="RunWell R7"), Asset(2, "T2", "Treadmill 2", None, model="RunWell R7"),
        Asset(3, "T3", "Treadmill 3", "near the door", model="RunWell R9"), Asset(4, "CB2", "Exercise bike 2", "cardio corner", model="PedalPro 5")]
REPORT = "complaints_report"
CHAT = [(r"flush", (REPORT, {"machine": "the toilet", "problem": "flush is broken"})), (r"pedal", (REPORT, {"machine": "CB2", "problem": "pedal is loose"})),
        (r"r9", (REPORT, {"machine": "RunWell R9", "problem": "not starting"})), (r"treadmill", (REPORT, {"machine": "treadmill", "problem": "not starting"}))]


async def begin():
    t = await talk(chat=CHAT)
    t.app.router.rules = [(r".", "service")]
    return t


async def rows(tenant, sql):
    async with db.tx(tenant) as c:
        return await db.rows(c, sql)


@pytest.mark.parametrize("words, tags", [("CB2", ["CB2"]), ("cb 2 pedal is loose", ["CB2"]), ("the RunWell R9", ["T3"]), ("R9", ["T3"]), ("the pedalpro one", ["CB2"]),
                                         ("the runwell treadmill", ["T1", "T2", "T3"]), ("treadmill r7", ["T1", "T2"]), ("treadmill 2", ["T2"]), ("water heater", [])])
def test_what_they_say_finds_it(words, tags):
    assert [a.tag for a in assets.find(words, RUNS)] == tags


def test_the_question_shows_what_tells_them_apart():
    assert saying.which(RUNS[:3]) == ("Which one: Treadmill 1 (T1, RunWell R7) by the window, Treadmill 2 (T2, RunWell R7) or Treadmill 3 (T3, RunWell R9) near the door?")
    assert saying.which(RUNS[:2]) == "Which one: Treadmill 1 (T1) by the window or Treadmill 2 (T2)?"         # one model: it helps nobody
    assert saying.which(RUNS * 2) == "Which one is it? Tell me its ID or its name."


def test_on_a_call_it_is_short():
    said = spoken(Ask("asset", saying.which(RUNS[:3])))
    assert "Treadmill 1 by the window" in said and "Treadmill 3 near the door" in said and "Treadmill 2 (T2" in said


def test_an_id_in_the_middle_of_a_question_is_that_one(gym, run):
    async def work():
        t = await begin()
        assert (await t.say("a treadmill is not starting"))[0].startswith("Which one: Treadmill 1 (T1")
        assert (await t.say("CB2 pedal is loose"))[0].startswith("I will ask you about that one next.")       # it was taken as Treadmill 2 once
        got = [*await t.say("T1"), *await t.say("yes")]
        assert got[0].startswith("Treadmill 1: not starting.") and "Exercise bike 2: pedal is loose" in got[-1]
    run(work())


def test_the_model_answers_the_question(gym, run):
    async def work():
        t = await begin()
        await t.say("a treadmill is not starting")
        assert (await t.say("the R9 one"))[0].startswith("Treadmill 3: not starting.")
    run(work())


def test_not_knowing_which_is_asked_once_and_told(gym, run):
    async def work():
        t = await begin()
        await t.say("a treadmill is not starting")
        assert await t.say("I don't know") == ["Shall I tell Suresh that one of them has a fault: Treadmill 1, Treadmill 2 or Treadmill 3: not starting?"]
        assert await t.say("yes") == ["Done. I have told Suresh."]
        [told] = [m.text for m in t.sent if m.to == "console:suresh"]
        assert "Ravi reported a fault, but does not know on which one" in told and not await rows(gym, "select 1 from complaint")
    run(work())


def test_what_is_not_on_record_is_told_then_added(gym, run):
    async def work():
        t = await begin()
        assert await t.say("the toilet flush is broken") == ["Toilet: flush is broken. I do not have it on record yet. Shall I tell Suresh?"]
        assert await t.say("yes") == ["Done. I have told Suresh."]
        assert not await rows(gym, "select 1 from asset where name = 'Toilet'")
        assert "Ravi reported a fault. Toilet: flush is broken. It is not on record yet." in t.sent[-1].text
        assert (await t.say("yes", "suresh"))[0].startswith("Done. I have added Toilet, with the ID ")
        assert "Your report is noted." in [m.text for m in t.sent if m.to == "console:ravi"][-1]
        [x] = await rows(gym, "select x.problem, x.raised_by, p.name, a.place from complaint x join asset a on a.id = x.asset join person p on p.id = x.raised_by where a.name = 'Toilet'")
        assert (x["problem"], x["name"], x["place"]) == ("flush is broken", "Ravi", None)
    run(work())


def test_staff_hear_when_it_is_not_added(gym, run):
    async def work():
        t = await begin()
        await t.say("the toilet flush is broken")
        await t.say("yes")
        await t.say("no", "suresh")
        assert "Suresh did not approve" in [m.text for m in t.sent if m.to == "console:ravi"][-1]
        assert not await rows(gym, "select 1 from asset where name = 'Toilet'")
    run(work())


def test_a_manager_adds_it_at_once(gym, run):
    async def work():
        t = await begin()
        assert "Shall I add it, with the ID" in (await t.say("the toilet flush is broken", "suresh"))[0]
        assert "I have added Toilet" in (await t.say("yes", "suresh"))[0]
    run(work())
