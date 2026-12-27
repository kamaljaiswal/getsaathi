"""The advice in a danger must fit it: nobody switches off what keeps a patient alive, or forces a door."""
import pytest
from test_steps import talk

from agentkit.sarvam.scripted import ScriptedRouter
from saathi.app import peril, questions, words

LIFE, SHUT, USUAL = (peril.OWN[k][0] for k in ("life", "trapped", "danger"))


@pytest.mark.parametrize("text, says", [
    ("ICU ventilator alarm baj raha hai, patient laga hua hai", LIFE), ("the pump stopped, patient is connected", LIFE), ("sparks near the patient", LIFE),
    ("lift B olage yaro sikkakondidare", SHUT), ("people are stuck inside the lift", SHUT), ("लिफ्ट में कोई फंस गया है", SHUT), ("hum lift mein phas gaye", SHUT),
    ("his finger is stuck in the machine", USUAL), ("smoke from the motor", USUAL)])
def test_the_advice(text, says):
    assert words.danger(text) and peril.warning(text) == says


@pytest.mark.parametrize("text", ["the patient monitor shows nothing", "the lift is stuck and people are waiting", "the lift door is stuck", "we locked the store room"])
def test_no_danger(text):
    assert not words.danger(text)


def test_what_people_and_managers_get(gym, run):
    async def work():
        t = await talk()
        assert (await t.say("sparks from T3, patient is on it"))[0] == LIFE
        [alarm] = [m.text for m in t.sent if m.to == "console:suresh"]
        assert "not switch it off" in alarm and "stop using it" not in alarm
    run(work())


def test_a_second_look_corrects_the_advice_once(gym, run):
    async def work():
        t = await talk()
        t.app.router = ScriptedRouter([(r"smoke", "life"), (r"smoke", "danger"), (r"smoke", "service")])
        got = await t.say("smoke, she cannot live without this")
        assert got[:2] == [USUAL, LIFE] and len([m for m in t.sent if m.to == "console:suresh"]) == 1
    run(work())


def test_advice_never_makes_a_danger_and_a_doubtful_one_is_the_usual():
    assert questions.peril_of({"danger": {"danger": 0.1}, "advice": {"life": 0.99}}, 0.3) is None
    assert questions.peril_of({"danger": {"danger": 0.4}, "advice": {"life": 0.5, "usual": 0.5}}, 0.3) == "danger"
    assert questions.peril_of({"danger": {"danger": 0.4}, "advice": {"life": 0.9}}, 0.3) == "life"
    assert questions.peril_of({}, 0.3) is None
