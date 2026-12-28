"""The second half of the story: the vendor answers, it is repaired, and somebody closes it. Today is Monday, 28 December 2026."""
import pytest
from test_steps import CHAT, Talk, saved

from agentkit.sarvam.scripted import ScriptedChat, ScriptedRouter
from agentkit.storage import db
from saathi.app import steps, vendor, wiring

ROUTES = [(r"cannot|nahi kar", "refused"), (r"tuesday|kal|wednesday|29|come|january|thursday", "day"), (r"done|ho gaya", "repaired"), (r"^(ok|thanks)", "thanks"),
          (r"cost|500|extra", "other"), (r"starting|cooling|working|loose", "service"), (r"where", "general")]
FIX = [(r"(\w+) is working", ("complaints_fix", {"machine": ""})), (r"broken again", ("complaints_report", {"machine": "T3", "problem": "not starting"})), *CHAT]


async def told(gym, *more):
    """Treadmill 3 is reported and FitWorld knows."""
    t = Talk(await wiring.build(lambda: ScriptedChat(rules=FIX), ScriptedRouter(ROUTES)))
    for text in ("T3 is not starting", "yes", *more):
        await t.say(text)
    return t


async def everyone(t, text, who):
    """What this message brought, to each person."""
    before = len(t.sent)
    await t.say(text, who=who)
    out = {}
    for m in t.sent[before:]:
        out.setdefault(m.to.split(":")[1], []).append(m.text)
    return out


def test_the_whole_story(gym, run):
    async def work():
        t = await told(gym)
        assert await t.say("tuesday", who="fitworld") == ["Treadmill 3, Pragati Gym. You will come on Tuesday, 29 December. Is that right?"]
        assert (await saved(gym))[0]["status"] == "told"                 # nothing before their yes
        got = await everyone(t, "haan", "fitworld")
        assert got["ravi"] == got["suresh"] == ["FitWorld will come for Treadmill 3 on Tuesday, 29 December."]
        assert got["fitworld"] == ["Thank you. I have told them."] and (await saved(gym))[0]["status"] == "visit"
        assert await t.say("it is working now") == ["Treadmill 3 is working again. Shall I ask Suresh to close it?"]
        got = await everyone(t, "yes", "ravi")
        assert got["suresh"] == ["Ravi says that Treadmill 3 is working. It is under FitWorld's warranty. Did FitWorld charge anything? I will close it after your answer."]
        got = await everyone(t, "no", "suresh")
        assert got["suresh"] == ["Closed: Treadmill 3. It was covered, so you paid nothing."]
        assert got["ravi"] == ["Treadmill 3 is repaired and closed. Thank you."]
        [one] = await saved(gym)
        assert (one["status"], one["amount"]) == ("closed", 0) and one["closed_at"]
    run(work())


@pytest.mark.parametrize("words, closes, note", [
    ("500 rupees", 500, "charged Rs 500, though Treadmill 3 is under their warranty"), ("I don't know", None, "Closed: Treadmill 3."),
    ("kuch nahi", 0, "you paid nothing")])
def test_what_it_cost(gym, run, words, closes, note):
    async def work():
        t = await told(gym, "it is working now", "yes")
        got = await everyone(t, words, "suresh")
        assert note in got["suresh"][0] and "500" not in " ".join(got["ravi"])      # staff see no prices
        [one] = await saved(gym)
        assert (one["status"], one["amount"]) == ("closed", closes)
        assert "paid nothing" not in got["suresh"][0] or closes == 0
    run(work())


def test_yes_they_charged_asks_how_much(gym, run):
    async def work():
        t = await told(gym, "it is working now", "yes")
        assert await t.say("yes", who="suresh") == ["How much did FitWorld charge for Treadmill 3? It is under FitWorld's warranty."] and (await saved(gym))[0]["status"] == "fixed"
        assert "Rs 1,500" in (await t.say("1,500", who="suresh"))[0]
    run(work())


def test_still_not_working_goes_back_to_the_vendor(gym, run):
    async def work():
        t = await told(gym, "it is working now", "yes")
        assert (await t.say("it is still not working", who="suresh"))[0].endswith("Shall I tell FitWorld again?")
        got = await everyone(t, "yes", "suresh")
        assert "still not working after the repair (not starting)" in got["fitworld"][0] and (await saved(gym))[0]["status"] == "told"
    run(work())


def test_the_vendor_says_it_is_repaired_and_the_person_decides(gym, run):
    async def work():
        t = await told(gym)
        assert "is repaired. Is that right?" in (await t.say("kaam ho gaya", who="fitworld"))[0]
        got = await everyone(t, "yes", "fitworld")
        assert got["ravi"] == ["FitWorld says that Treadmill 3 is repaired. Is it working now?"] and (await saved(gym))[0]["status"] == "told"
        assert "Shall I tell FitWorld again?" in (await t.say("no"))[0]
        assert "FitWorld" in (await t.say("no"))[0] or (await saved(gym))[0]["status"] == "told"
        await t.say("done", who="fitworld")
        await t.say("yes", who="fitworld")
        got = await everyone(t, "haan", "ravi")
        assert "Did FitWorld charge anything?" in got["suresh"][0] and (await saved(gym))[0]["status"] == "fixed"
    run(work())


def test_the_vendor_changes_the_day_or_refuses(gym, run):
    async def work():
        t = await told(gym)
        await t.say("tuesday", who="fitworld")
        assert "Wednesday, 30 December" in (await t.say("no no, wednesday", who="fitworld"))[-1]
        await t.say("yes", who="fitworld")
        assert (await t.say("thursday", who="fitworld")) and "now come" in (await everyone(t, "yes", "fitworld"))["ravi"][0]
        assert "Shall I tell them so?" in (await t.say("cannot do this", who="fitworld"))[0]
        assert "cannot repair Treadmill 3" in (await everyone(t, "yes", "fitworld"))["suresh"][0]
        assert (await saved(gym))[0]["status"] == "refused"
    run(work())


def test_a_day_that_is_not_clear_is_asked_for(gym, run):
    async def work():
        t = await told(gym)
        for text in ("I will come", "tuesday or wednesday", "ok"):
            assert (await t.say(text, who="fitworld"))[-1].startswith("Which day can you come?"), text
        assert "29 December" in (await t.say("kal", who="fitworld"))[-1]
    run(work())


def test_anything_else_reaches_the_manager_in_the_vendors_words(gym, run):
    async def work():
        t = await told(gym)
        got = await everyone(t, "I will need an extra part for it", "fitworld")
        assert got["suresh"] == ['FitWorld wrote about Treadmill 3: "I will need an extra part for it"'] and "ravi" not in got
        assert (await saved(gym))[0]["amount"] is None
        assert (await t.say("thanks", who="coolcare")) == [vendor.THANKS]
    run(work())


def test_a_day_and_something_else(gym, run):
    async def work():
        t = await told(gym)
        got = await everyone(t, "naale bartini, some extra parts are needed", "fitworld")
        assert "29 December" in got["fitworld"][-1] and "extra parts" in got["suresh"][0]
        assert (await saved(gym))[0]["status"] == "told"
    run(work())


def test_two_repairs_with_one_vendor(gym, run):
    async def work():
        t = await told(gym)
        async with db.tx(gym) as c:
            await c.execute("insert into complaint (tenant, asset, problem, raised_by, vendor, status) select %s, a.id, 'noisy', p.id, v.id, 'told'"
                            " from asset a, person p, vendor v where a.tag = 'T1' and p.name = 'Suresh' and v.name = 'FitWorld'", (gym,))
        assert await t.say("tuesday", who="fitworld") == ["Which one: Treadmill 1 (T1, RunWell R7) by the window or Treadmill 3 (T3, RunWell R9) near the door?"]
        assert "Treadmill 1, Pragati Gym" in (await t.say("the one by the window", who="fitworld"))[0]
        await t.say("yes", who="fitworld")
        assert [r["status"] for r in await saved(gym)] == ["told", "visit"]
    run(work())


def test_nothing_to_close_and_closed_by_somebody_else(gym, run):
    async def work():
        t = await told(gym, "it is working now", "yes")
        async with db.tx(gym) as c:
            await c.execute("update complaint set status = 'closed'")
        assert await t.say("no", who="suresh") == ["That one is already closed."]
        assert await t.say("no", who="suresh") == [steps.NOTHING]
    run(work())


def test_broken_again_after_the_repair_is_a_new_report(gym, run):
    async def work():
        t = await told(gym, "it is working now", "yes")
        assert (await t.say("T3 is broken again not starting"))[-1].endswith("Shall I tell FitWorld?")
    run(work())


def test_a_manager_asks_a_vendor_without_cover(gym, run):
    asks = [(r"ping the fitworld", ("complaints_ask", {"machine": "T1", "vendor": "FitWorld", "note": "we would renew the AMC"})),
            (r"T1 is noisy", ("complaints_report", {"machine": "T1", "problem": "loud noise"})), *CHAT]

    async def work():
        t = Talk(await wiring.build(lambda: ScriptedChat(rules=asks), ScriptedRouter([(r"noisy|ping", "service"), *ROUTES])))
        for text in ("T1 is noisy", "yes"):
            await t.say(text)
        assert (await saved(gym))[0]["status"] == "open"
        [question] = await t.say("ping the fitworld, we would renew the AMC", who="suresh")
        assert "they may charge" in question and "we would renew the AMC" in question and question.endswith("Shall I send it?")
        assert (await saved(gym))[0]["status"] == "open"                    # nothing before the yes
        got = await everyone(t, "yes", "suresh")
        assert "Treadmill 1" in got["fitworld"][0] and got["suresh"] == ["Done. I have written to FitWorld."]
        assert (await saved(gym))[0]["status"] == "told"
    run(work())


@pytest.mark.parametrize("said, kept", [("remind the vendor about treadmill 1", False), ("ask FitWorld to repair treadmill 1, we would take an AMC", True)])
def test_no_note_is_made_up_for_an_admin_who_added_nothing(gym, run, said, kept):
    async def work():
        asks = [(r"treadmill 1 is", ("complaints_report", {"machine": "T1", "problem": "noisy"})),
                (r"treadmill 1", ("complaints_ask", {"machine": "T1", "vendor": "FitWorld", "note": "we would take an AMC" if kept else "nobody has come yet"}))]
        t = Talk(await wiring.build(lambda: ScriptedChat(rules=asks), ScriptedRouter([(r".", "service")])))
        await t.say("treadmill 1 is noisy", "suresh")
        await t.say("yes", "suresh")
        got = (await t.say(said, "suresh"))[-1]
        assert "Shall I send it?" in got and ("Suresh adds" in got) is kept
    run(work())
