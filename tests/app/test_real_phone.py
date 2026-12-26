"""What went wrong on a real phone, or in the same talk on the WhatsApp road."""
import pytest
from test_steps import CHAT, ROUTES, Talk, saved
from test_vendor import FIX, ROUTES as VENDOR, everyone

from agentkit.sarvam.scripted import ScriptedChat, ScriptedRouter
from agentkit.storage import db
from saathi.app import steps, wiring
from saathi.modules import assets
from saathi.modules.assets import Asset

ASK = (r"ask fitworld", ("complaints_ask", {"machine": "cross trainer", "vendor": "FitWorld"}))
BROKEN = (r"trainer is not", ("complaints_report", {"machine": "cross trainer", "problem": "not working"}))


async def talk(*chat, routes=()):
    return Talk(await wiring.build(lambda: ScriptedChat(rules=[*chat, *FIX, *CHAT]), ScriptedRouter([*routes, *VENDOR, *ROUTES[1:]])))


def test_a_vendor_who_gets_no_messages_is_named(gym, run):
    """This said "I did not understand"."""
    async def work():
        async with db.tx(gym) as c:
            await c.execute("update vendor set address = null, messages_ok_at = null")
        t = await talk(ASK, BROKEN, routes=[("trainer", "service")])
        for text in ("the cross trainer is not working", "yes"):
            await t.say(text, "suresh")
        assert await t.say("ask fitworld to fix the cross trainer", "suresh") == ["FitWorld has not agreed to get messages from me, so please call them. If they agree to it, send me their number here."]
    run(work())


def test_nothing_reported_yet_is_said(gym, run):
    async def work():
        t = await talk(ASK, routes=[("trainer", "service")])
        assert "Nothing about Cross trainer waits for a vendor" in (await t.say("ask fitworld to fix the cross trainer", "suresh"))[-1]
    run(work())


@pytest.mark.parametrize("words", ["no, T2", "no, treadmill 2", "nahi, T2 wala", "sorry, I mean T2"])
def test_a_correction_that_router_and_agent_both_miss(gym, run, words):
    """The agent called no tool, the old question came again, and "yes" saved the wrong one."""
    async def work():
        t = Talk(await wiring.build(lambda: ScriptedChat(rules=[(r"T1", ("complaints_report", {"machine": "T1", "problem": "noisy"})), (r".", "Okay.")]), ScriptedRouter([("noisy|T2|treadmill 2", "service"), *ROUTES[1:]])))
        await t.say("T1 is noisy")
        got = await t.say(words)
        assert steps.CHANGED in got and got[-1].startswith("Treadmill 2: noisy.")
        await t.say("yes")
        [one] = await saved(gym)
        async with db.tx(gym) as c:
            assert (await assets.get(c, one["asset"])).tag == "T2" and one["problem"] == "noisy"
    run(work())


def test_no_bike_1_at_the_approval(gym, run):
    """It asked about bike 2 again. The vendor hears nothing until the yes, and then about the right one."""
    async def work():
        t = Talk(await wiring.build(lambda: ScriptedChat(rules=[(r"noisy", ("complaints_report", {"machine": "Exercise bike 2", "problem": "noisy"})), (r".", "Okay.")]),
                                    ScriptedRouter([("noisy|bike", "service"), *ROUTES[1:]])))
        assert "Exercise bike 2: noisy. It is at cardio corner. Its tag is CB2." in (await t.say("Exercise bike 2 is noisy"))[-1]
        got = await t.say("no, bike 1")
        assert steps.CHANGED in got and got[-1].startswith("Exercise bike 1: noisy. It is at cardio corner. Its tag is CB1.")
        assert await saved(gym) == []
        await t.say("yes")
        [one] = await saved(gym)
        async with db.tx(gym) as c:
            assert (await assets.get(c, one["asset"])).tag == "CB1"
    run(work())


def test_the_question_shows_where_it_is():
    """"Bike 2" heard as "bike 1" fits one thing well: only the place or the tag shows that it is the wrong one."""
    here = [Asset(1, "CB1", "Exercise bike 1", "cardio corner"), Asset(2, "CB2", "Exercise bike 2", "cardio corner"), Asset(3, "F1", "Fan 1", "near the door"),
            Asset(4, "F2", "Fan 2", "hall"), Asset(5, "R1", "Router"), Asset(6, "P1", "Pump 1"), Asset(7, "P2", "Pump 2")]
    assert [assets.where(a, here) for a in here] == ["It is at cardio corner. Its tag is CB1.", "It is at cardio corner. Its tag is CB2.", "It is near the door.", "It is at hall.", "",
                                                     "Its tag is P1.", "Its tag is P2."]


def test_what_names_no_other_one(gym, run):
    async def work():
        async with db.tx(gym) as c:
            everything = await assets.everything(c)
        now = next(a for a in everything if a.tag == "T1")
        for text in ("not T2", "no, not T2", "no, T2 nahi", "no, T1", "no", "no, treadmill", "no problem with T2", "no, T2 is on fire", "T2", "no, T2 T3", "no 2"):
            assert assets.named_instead(text, now, everything) is None, text
        assert assets.named_instead("no, T2", now, everything).tag == "T2"
        bikes = [Asset(1, "CB1", "Exercise bike 1", "cardio corner"), Asset(2, "CB2", "Exercise bike 2", "cardio corner"), Asset(3, "S2", "Spin bike 2", "cardio corner")]
        for text in ("no, bike 1", "nahi, bike 1", "no, the bike 1 one", "sorry, exercise bike 1"):
            assert assets.named_instead(text, bikes[1], bikes) == bikes[0], text
        for text in ("no, 1", "no, bike", "no, 1 bike is broken", "no, bike 3", "no, not bike 1", "no, bike 1 nahi", "no, bike 1 2"):
            assert assets.named_instead(text, bikes[1], bikes) is None, text
        assert assets.named_instead("no, bike 2", bikes[0], bikes) is None                # two of them: we ask again
    run(work())


@pytest.mark.parametrize("said, refuse", [("we fixed it ourselves for 200", False), ("it is repaired now for 200", True)])
def test_a_repair_that_was_not_the_vendors(gym, run, said, refuse):
    """It said "FitWorld charged Rs 200", though FitWorld had refused, and counted the money as theirs."""
    async def work():
        t = await talk((r"for 200", ("complaints_fix", {"machine": "T3", "charged": "for 200"})), routes=[("for 200", "service")])
        for text in ("T3 is not starting", "yes"):
            await t.say(text)
        if refuse:
            await everyone(t, "we cannot do this", "fitworld")
            await everyone(t, "yes", "fitworld")
            assert (await saved(gym))[0]["status"] == "refused"
        assert await t.say(said, "suresh") == ["Good, Treadmill 3 is working. The repair cost Rs 200. Shall I close it?"]
        got = " ".join(await t.say("yes", "suresh"))
        [one] = await saved(gym)
        assert "Closed: Treadmill 3." in got and "FitWorld" not in got
        assert (one["status"], one["amount"], one["vendor"]) == ("closed", 200, None)
    run(work())
