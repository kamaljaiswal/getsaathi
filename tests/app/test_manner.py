"""How we speak in a place is in its file. It changes words, never what anybody may do."""
from dataclasses import replace
from pathlib import Path

import pytest
from test_steps import Talk

from agentkit import drafts
from agentkit.identity import Caller, Manner
from agentkit.sarvam.scripted import ScriptedChat, ScriptedRouter
from agentkit.storage import db
from saathi.app import header, manner, sample, steps, wiring
from saathi.app.settings import settings
from saathi.modules import people
from saathi.modules.complaints.actions import ReportFault

SAMPLES = Path(__file__).parent.parent.parent / "sample"


@pytest.mark.parametrize("given, wrong", [
    ({"thing": "device", "rules": "none"}, "only"), ({"thing": "Device!"}, "thing"), ({"thing": 3}, "thing"), ({"tone": "a\nb"}, "one line"),
    ({"tone": "x" * 101}, "one line"), ({"examples": ["a"] * 6}, "up to 5"), ({"examples": "one"}, "list"), ({"examples": ['say "yes"']}, "quotes"), ("warm", "only")])
def test_a_mistake_in_the_file_is_told(given, wrong):
    with pytest.raises(ValueError, match=wrong):
        manner.read(given)


def test_nothing_written_is_as_usual():
    assert manner.read(None) is None and manner.tell(Manner()) == [] and manner.example(Manner()) == ""


def test_an_office_has_devices(gym, run):
    """The same code and the same agents: only the file differs."""
    sample.load(settings().owner_url, SAMPLES / "office.yaml")

    async def work():
        t = Talk(await wiring.build(lambda: ScriptedChat(rules=[(r"broken", ("complaints_report", {"machine": "", "problem": "broken"}))]),
                                    ScriptedRouter([(r"hello", "greeting"), (r"broken", "service"), (r".", "general")])))
        assert (await t.say("hello", "farhan"))[0].endswith("For example: laptop 11 is not starting.")
        assert (await t.say("it is broken", "farhan"))[-1] .startswith("Which one: Laptop 11")
    run(work())


def test_what_the_agent_is_told(gym, run):
    async def work():
        async with db.tx(gym) as c:
            me = await manner.known(c, await people.get(c, (await people.at("console:ravi")).id))
        said = header.write(steps.Turn(me, None), "", False)
        assert me.manner.thing == "machine" and "is called" not in said and "Tone here: warm" in said and "treadmill 3 is not starting" in said
        office = Caller(1, 1, "F", "staff", "x", manner=Manner("device", "calm"))
        said = header.write(steps.Turn(office, None), "", False)
        assert 'called "device"' in said and "never a rule" in said and "\n" not in said and "take one of these" not in said
    run(work())


def test_a_question_is_the_same_on_every_road(gym, run):
    """The panel, a phone call and the morning round do not load the manner, so what a draft asks must not need it."""
    async def work():
        async with db.tx(gym) as c:
            me = replace(await people.at("console:ravi"), turn="t1")
            for road in (me, replace(me, manner=Manner("device"))):
                asked = await ReportFault().prepare(c, road, {"words": "", "problem": "broken", "said": "it is broken"})
                assert asked.question == "Which one is it?"
    run(work())


def test_one_that_waited_opens_without_the_wrong_word(gym, run):
    """An office. What waits is opened by a caller who comes straight from the records, as in the panel."""
    t = sample.load(settings().owner_url, SAMPLES / "office.yaml")

    async def work():
        await wiring.build(lambda: ScriptedChat(rules=[]), ScriptedRouter([]))
        async with db.tx(t) as c:
            await c.execute("insert into asset (tenant, tag, name) values (%s, 'X1', 'Projector')", (t,))       # too many to name them all
            anita = replace((await people.managers(c))[0], turn="t1")
            assert anita.manner == Manner()
            await drafts.start(c, anita, "assets.register", {"name": "scanner"})
            await drafts.start(c, anita, "complaints.report", {"words": "", "problem": "broken", "said": "it is broken"})
            out = await drafts.drop(c, anita, await drafts.current(c, anita))
        assert out[-1].text == "Which one is it?" and not any("machine" in o.text for o in out)
    run(work())
