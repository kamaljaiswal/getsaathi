"""An admin's own words at the end of a repair, as they came on the phone."""
import pytest
from test_vendor import everyone, saved, told


async def asked(gym):
    t = await told(gym, "it is working now", "yes")
    return t


@pytest.mark.parametrize("words, cost", [("Rs 500 minor issue wire.", 500), ("500 rupees, belt problem", 500), ("Rs 1,500 leaking pipe", 1500), ("yes it is fixed. no charge", 0)])
def test_a_price_with_what_was_wrong(gym, run, words, cost):
    async def work():
        t = await asked(gym)
        await everyone(t, words, "suresh")
        [x] = await saved(gym)
        assert (x["status"], x["amount"]) == ("closed", cost)
    run(work())


@pytest.mark.parametrize("words", ["Rs 500 but same problem", "they took Rs 500 and it is still not working", "it is not working", "500 rupees, abhi bhi kharab hai"])
def test_a_price_and_still_broken(gym, run, words):
    async def work():
        t = await asked(gym)
        assert "Shall I tell FitWorld again?" in (await t.say(words, who="suresh"))[-1]
        assert (await saved(gym))[0]["status"] == "fixed"
    run(work())


def test_yes_it_is_fixed_is_about_the_same_one(gym, run):
    async def work():
        t = await asked(gym)
        assert await t.say("Yes it fixed now", who="suresh") == [
            "Good, Treadmill 3 is working. It is under FitWorld's warranty. Did FitWorld charge anything? I will close it after your answer."]
        assert await t.say("yes", who="suresh") == ["How much did FitWorld charge for Treadmill 3? It is under FitWorld's warranty."]
        assert await t.say("Yes it fixed now", who="suresh") == ["How much did FitWorld charge for Treadmill 3? It is under FitWorld's warranty."]
        assert "Closed: Treadmill 3." in (await t.say("Rs 500 minor issue wire.", who="suresh"))[0]
    run(work())


@pytest.mark.parametrize("words, score, warned", [("Rs 500 minor issue wire.", 0.4, False), ("Rs 500, but the wire hangs out", 0.7, True), ("the wire looks odd", 0.4, True), ("Rs 500 but it sparks", 0.0, True)])
def test_a_price_is_no_alarm(gym, run, words, score, warned):
    async def work():
        t = await asked(gym)
        before = t.app.router.decide

        async def decide(text, questions):
            return {**await before(text, questions), "danger": {"danger": score, "none": 1 - score}}
        t.app.router.decide = decide
        got = await t.say(words, who="suresh")
        assert any(x.startswith("Please stop using it") for x in got) == warned
    run(work())


def test_the_model_reports_an_open_one_again(gym, run):
    """Asked about the cable machine, it also reported the camera that it knew was open."""
    from agentkit.sarvam.scripted import ScriptedChat, ScriptedRouter
    from saathi.app import wiring
    from test_steps import Talk
    calls = [("complaints_report", {"machine": m, "problem": "not working"}) for m in ("CCTV camera", "Cable machine")]

    async def work():
        t = Talk(await wiring.build(lambda: ScriptedChat(rules=[(r"cctv", calls[0])]), ScriptedRouter([(r"not", "service")])))
        await t.say("CCTV camera is not working", who="suresh")
        await t.say("yes", who="suresh")
        t.app.agents["service"].model = lambda _: ScriptedChat(rules=[(r"cable", calls)])
        assert (await t.say("Cable machine is not working", who="suresh"))[-1].startswith("Cable machine: not working.")
        assert not any("Which" in x or "CCTV" in x for x in await t.say("yes", who="suresh"))
        assert len(await saved(gym)) == 2
    run(work())


def test_a_vendor_is_asked_once_about_one_thing(gym, run):
    from agentkit.sarvam.scripted import ScriptedChat, ScriptedRouter
    from saathi.app import wiring
    from test_steps import Talk
    rules = [(r"ask", ("complaints_ask", {"machine": "Water purifier", "vendor": "FitWorld"})), (r"leaking", ("complaints_report", {"machine": "Water purifier", "problem": "leaking"}))]

    async def work():
        t = Talk(await wiring.build(lambda: ScriptedChat(rules=rules), ScriptedRouter([(r"ask|leaking", "service")])))
        await t.say("Water purifier is leaking", who="suresh")
        await t.say("yes", who="suresh")
        [first] = await t.say("ask FitWorld to fix the water purifier", who="suresh")
        assert await t.say("can you ask FitWorld to fix water purifier", who="suresh") == [first]
        got = await everyone(t, "yes", "suresh")
        assert got["suresh"] == ["Done. I have written to FitWorld."] and len(got["fitworld"]) == 1
    run(work())


def test_who_names_a_vendor_is_not_off_topic(gym, run):
    from agentkit.sarvam.scripted import ScriptedChat, ScriptedRouter
    from saathi.app import steps, wiring
    from test_steps import Talk

    async def work():
        t = Talk(await wiring.build(lambda: ScriptedChat(rules=[(r"coming", ("complaints_mine", {}))]), ScriptedRouter([(r"when|cricket", "off_topic")])))
        assert await t.say("when is FitWorld coming", who="suresh") == ["There are no fault reports to show."]
        assert await t.say("who won the cricket match", who="suresh") == [steps.OFF_TOPIC]
    run(work())
