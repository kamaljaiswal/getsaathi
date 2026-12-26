"""Faults found by playing the scenarios on 26 December 2026. Each stays fixed."""
from datetime import date

import pytest
from test_records import chat as records, rows
from test_steps import Talk, saved, talk
from test_vendor import ROUTES, everyone, told

from agentkit.messages import Outbound
from agentkit.sarvam.scripted import ScriptedChat, ScriptedRouter
from saathi.app import wiring
from saathi.app.speaking import Speaker
from saathi.modules.cover.dates import span


@pytest.mark.parametrize("until, since", [("one more year", ""), ("1 more year", ""), ("another year", ""), ("ek aur saal", ""), ("1 year", "from today"),
                                          ("1 year", "starting today"), ("1 year", "aaj se"), ("1 year from today", "")])
def test_how_long_in_other_words(until, since):
    today = date(2026, 12, 28)
    assert span(until, since, today)[1] == date(2027, 12, 27)
    assert span("one more year", "", today, date(2027, 1, 2))[1] == date(2028, 1, 2)       # a renewal counts from the end of the old one
    assert span("some more years", "", today)[1] is None and span("1 year", "from the day we bought it", today)[1] is None


def test_a_paper_for_a_thing_we_have_adds_no_second_one(gym, run):
    from test_records import CHAT
    CHAT.insert(0, (r"bench press got an amc", [("assets_register", {"name": "bench press"}), ("cover_record", {"thing": "bench press", "kind": "amc", "vendor": "FitWorld", "until": "1 year", "since": "from today", "left_out": "nothing"})]))
    try:
        _, got = records(gym, run, "the bench press got an amc with FitWorld for 1 year from today", "yes")
    finally:
        CHAT.pop(0)
    assert "Bench press: AMC with FitWorld" in got[0][-1] and "Saved" in got[1][0]
    assert len(run(rows(gym, "select 1 as x from asset where name like 'Bench press%'"))) == 1


def test_not_this_week_is_no_refusal(gym, run):
    async def work():
        t = await told(gym)
        t.app.router.rules = [(r"this week", "later"), *ROUTES]
        got = await everyone(t, "I cannot come this week, not before 11", "fitworld")
        assert got["fitworld"] == ["Which day can you come? It is for Treadmill 3 at Pragati Gym."]
        assert "I cannot come this week" in got["suresh"][0] and (await saved(gym))[0]["status"] == "told"
        assert "Friday, 1 January" in (await t.say("friday", who="fitworld"))[0]
    run(work())


async def cancels(gym, *more):
    t = await told(gym, *more)
    t.app.router.rules = [(r"cancel my", "service"), *ROUTES]
    return t


@pytest.mark.parametrize("machine", ["", "treadmill 3"])       # the second is the agent's own finding from the talk
def test_cancel_my_complaint_is_not_it_works(gym, run, machine):
    from test_vendor import FIX
    FIX.insert(0, (r"cancel my", ("complaints_cancel", {"machine": machine})))

    async def work():
        t = await cancels(gym)
        assert "cancel this report without a repair. I will tell FitWorld" in (await t.say("please cancel my complaint"))[0]
        got = await everyone(t, "yes", "ravi")
        assert "cancelled" in got["ravi"][0] and "Please do not come for it" in got["fitworld"][0] and "Ravi cancelled" in got["suresh"][0]
        assert (await saved(gym))[0]["status"] == "cancelled"
        assert "no open report" in " ".join(await t.say("please cancel my complaint"))
    try:
        run(work())
    finally:
        FIX.pop(0)


def test_we_fixed_it_ourselves_for_200(gym, run):
    """No vendor came, and it cost something. This ended in "please try again"."""
    async def work():
        from test_vendor import FIX
        t = Talk(await wiring.build(lambda: ScriptedChat(rules=[(r"ourselves", ("complaints_fix", {"machine": "bench press", "charged": "for 200"})), (r"seat", ("complaints_report", {"machine": "bench press", "problem": "seat is torn"})), *FIX]),
                                    ScriptedRouter([(r"seat|ourselves", "service")])))
        for text in ("the bench press seat is torn", "yes"):
            await t.say(text)
        assert await t.say("close the bench press complaint, we fixed it ourselves for 200", who="suresh") == ["Good, Bench press is working. The repair cost Rs 200. Shall I close it?"]
        await t.say("yes", who="suresh")
        [one] = await saved(gym)
        assert (one["status"], one["amount"]) == ("closed", 200)
    run(work())


def test_whole_names_stay_as_written_and_plain_places_do_not(gym, run):
    seen = {}

    async def translate(text, language, own_letters, names=()):
        seen["names"] = names
        return text

    async def work():
        await talk()
        from test_speaking import language
        await language(gym, "Suresh", "hi")
        await Speaker(translate)(gym, Outbound("console:suresh", "FitWorld will come for Treadmill 3, near the door, on Thursday, 31 December."), False)
    run(work())
    assert {"Treadmill 3", "FitWorld"} <= set(seen["names"]) and "near the door" not in seen["names"]


def test_the_preview_of_a_message_is_one_quote(gym, run):
    from saathi.modules.complaints.ask import _says_more
    assert not _says_more("ping them to repair treadmill 1", "Treadmill 1 T1 FitWorld") and not _says_more("", "x")
    assert _says_more("we would take an AMC", "Treadmill 1 T1 FitWorld")
