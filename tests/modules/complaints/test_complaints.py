"""Every way a report can go, through real drafts and a real database, without a model."""
import asyncio
from dataclasses import replace
from uuid import uuid4

import pytest

from agentkit import drafts
from agentkit.storage import db
from saathi.modules import complaints, people
from saathi.modules.complaints import rules


class Play:
    """One person talking about one report."""

    def __init__(self, gym, who="ravi"):
        self.gym, self.who = gym, who

    async def report(self, words="", problem="", part="", said=None) -> str:
        self.me = replace(await people.at(f"console:{self.who}"), turn=uuid4().hex)
        said = f"{words} {problem}" if said is None else said
        async with db.tx(self.gym) as c:
            await drafts.start(c, self.me, "complaints.report", {"words": words, "problem": problem, "part": part, "said": said})
            return drafts.show(await drafts.current(c, self.me), "x").text

    async def say(self, text) -> str | None:
        async with db.tx(self.gym) as c:
            out = await drafts.answer(c, self.me, await drafts.current(c, self.me), text)
            return out and out[0].text

    async def yes(self) -> dict[str, str]:
        async with db.tx(self.gym) as c:
            self.out = await drafts.yes(c, self.me, await drafts.current(c, self.me))
            return {o.to.split(":")[1]: o.text for o in self.out}


@pytest.fixture
def play(gym):
    drafts.register([complaints.MODULE])
    return Play(gym)


async def sql(gym, text, *args):
    async with db.tx(gym) as c:
        await c.execute(text, args)


async def saved(gym) -> list[dict]:
    async with db.tx(gym) as c:
        return await db.rows(c, "select * from complaint order by id")


def test_which_one_then_the_vendor_is_told_after_the_yes(gym, run, play):
    async def work():
        assert await play.report("treadmill", "not starting") == (
            "Which one: Treadmill 1 (T1, RunWell R7) by the window, Treadmill 2 (T2, RunWell R7) in the middle or Treadmill 3 (T3, RunWell R9) near the door?")
        assert await play.say("is the hall ac under amc?") is None
        assert await play.say("mooru") == ("Treadmill 3: not starting. It is near the door. It is under FitWorld's warranty until 30 June 2027, except the belt. "
                                           "Shall I tell FitWorld?")
        assert await saved(gym) == []
        told = await play.yes()
        assert told == {
            "fitworld": "Hello FitWorld. This is from Pragati Gym. Treadmill 3 (T3, RunWell R9) needs a repair: not starting. Ask for Ravi when you come. Which day can you come?",
            "ravi": "Done. I have told FitWorld.", "suresh": "Ravi reported a fault. Treadmill 3: not starting. I have told FitWorld."}
        [row] = await saved(gym)
        assert (row["status"], row["covered"], row["told_at"] is not None) == ("told", True, True)
        assert row["vendor"] and row["contract"] and play.out[0].about == {"complaint": row["id"], "request": True}
    run(work())


def test_no_machine_is_never_invented(gym, run, play):
    async def work():
        assert await play.report("water purifier", "leaking", said="it is leaking") == "Which one is it?"
        assert await play.say("is the hall ac under amc?") is None and await play.say("the lift") is None
        assert (await play.say("treadmill")).startswith("Which one: Treadmill 1")
        assert (await play.say("near the door")).startswith("Treadmill 3: leaking.")
    run(work())


def test_what_is_wrong(gym, run, play):
    async def work():
        assert await play.report("hall ac", "not cooling", said="hall ac kharab hai") == "What is wrong with Hall AC?"
        for no_answer in ("when will they come?", "yes", "hello"):
            assert await play.say(no_answer) is None
        assert (await play.say("Is not cooling.")).startswith("Hall AC: Is not cooling. It is at main hall. It is under CoolCare's AMC until 4 January.")
        await play.yes()
        assert (await saved(gym))[0]["problem"] == "Is not cooling"
    run(work())


def test_a_vague_answer_is_taken_the_second_time(gym, run, play):
    async def work():
        assert "What is wrong" in await play.report("hall ac", "")
        assert (await play.say("kharab ho gaya")).startswith("Hall AC: kharab ho gaya.")
    run(work())


def test_no_cover(gym, run, play):
    async def work():
        assert await play.report("water purifier", "leaking") == (
            "Water purifier: leaking. It is at reception. I found no warranty or AMC for it. Shall I note this fault and tell Suresh?")
        assert await play.yes() == {"ravi": "Done. I have noted the fault and told Suresh.",
                                    "suresh": "Ravi reported a fault. Water purifier: leaking. I found no warranty or AMC for it. "
                                              "No vendor has been told yet. Name one, such as FitWorld or CoolCare, and I will ask them to repair it."}
        [row] = await saved(gym)
        assert (row["status"], row["vendor"], row["covered"], row["told_at"]) == ("open", None, False, None)
    run(work())


def test_a_part_the_paper_leaves_out(gym, run, play):
    async def work():
        text = await play.report("T3", "belt is torn")
        assert "does not include the belt" in text and "tell Suresh" in text
        assert set(await play.yes()) == {"ravi", "suresh"}
        assert (await saved(gym))[0]["part"] == "belt"
    run(work())


def test_unsure(gym, run, play):
    async def work():
        await sql(gym, "update contract set covers_rest = null")
        text = await play.report("T3", "not starting")
        assert "FitWorld will have to come" in text and text.endswith("Shall I tell FitWorld?")
        assert "fitworld" in await play.yes()
        assert (await saved(gym))[0]["covered"] is None
    run(work())


def test_a_vendor_who_did_not_agree_gets_nothing(gym, run, play):
    async def work():
        await sql(gym, "update vendor set messages_ok_at = null")
        text = await play.report("T3", "not starting")
        assert "please call them" in text and text.endswith("Shall I note this fault and tell Suresh?")
        told = await play.yes()
        assert set(told) == {"ravi", "suresh"} and "Please call FitWorld" in told["ravi"]
        [row] = await saved(gym)
        assert row["status"] == "open" and row["vendor"]
    run(work())


def test_two_vendors_cover_it(gym, run, play):
    async def work():
        await sql(gym, """insert into contract (tenant, asset, vendor, kind, ends, covers_rest) select tenant, asset,
                          (select id from vendor where name = 'FitWorld'), kind, ends, true from contract where kind = 'amc'""")
        assert (await play.report("hall ac", "not cooling")).endswith("Which of them shall I tell?")
        assert await play.say("both of them?") is None
        assert (await play.say("coolcare")).endswith("Shall I tell CoolCare?")
        assert "coolcare" in await play.yes()
    run(work())


def test_already_reported(gym, run, play):
    async def work():
        await play.report("T3", "not starting")
        await play.yes()
        boss = Play(gym, "suresh")
        assert await boss.report("T3", "stopped") == (
            "Ravi already reported this (Treadmill 3: not starting). Shall I add you to it?")
        assert await boss.yes() == {"suresh": "Done. I have added you to it."}
        [row] = await saved(gym)
        assert row["also"] == [boss.me.id]
        assert (await boss.report("T3", "stopped")).startswith("You already reported this")      # alone: nobody to remind
        assert await boss.yes() == {"suresh": "Done. I have noted it."}
        assert (await play.report("T3", "still dead")).endswith("Shall I remind Suresh?")
        assert "still not repaired" in (await play.yes())["suresh"] and len(await saved(gym)) == 1
        async with db.tx(gym) as c:
            assert [x.id for x in await complaints.open_on(c, row["asset"])] == [row["id"]]
            assert len(await complaints.recent(c, play.me)) == len(await complaints.recent(c, boss.me)) == 1
    run(work())


def test_another_fault_on_the_same_machine_is_not_lost(gym, run, play):
    async def work():
        await play.report("T3", "belt is torn")
        await play.yes()
        boss = Play(gym, "suresh")
        asked = await boss.report("T3", "sparks from the motor")
        assert "sparks from the motor. This is apart from what is already reported: belt is torn." in asked and asked.endswith("Shall I tell FitWorld?")
        assert "sparks from the motor" in (await boss.yes())["fitworld"]
        assert [r["problem"] for r in await saved(gym)] == ["belt is torn", "sparks from the motor"]
        assert (await boss.report("T3", "belt is torn and loose")).startswith("Ravi already reported this")
        assert "loose" in (await boss.yes() and (await saved(gym))[0]["problem"])
    run(work())


def test_two_people_say_yes_to_the_same_fault_at_once(gym, run, play):
    async def work():
        boss = Play(gym, "suresh")
        await play.report("T3", "not starting")
        await boss.report("T3", "not starting")
        one, two = await asyncio.gather(play.yes(), boss.yes())
        assert len(await saved(gym)) == 1
        second = two["suresh"] if "fitworld" in one else one["ravi"]
        assert "already reported this" in second and ("fitworld" in one) != ("fitworld" in two)
    run(work())


def test_after_noting_a_fault_an_admin_hears_what_to_do_next(gym, run, play):
    async def work():
        boss = Play(gym, "suresh")
        await boss.report("T1", "noisy")                 # its warranty has ended
        assert "FitWorld covered it before: tell me to ask them" in (await boss.yes())["suresh"]
        await sql(gym, "update vendor set messages_ok_at = null")
        await boss.report("water purifier", "leaking")
        assert "I cannot write to any. Please call one" in (await boss.yes())["suresh"]
    run(work())


def test_still_not_working_is_about_their_only_report(gym, run, play):
    from agentkit.identity import current_caller
    from dataclasses import replace
    from fastmcp import Client
    from saathi.app import wiring
    from agentkit.mcp import server

    async def work():
        await play.report("water purifier", "leaking")
        await play.yes()
        token = current_caller.set(replace(play.me, tools=frozenset({"complaints_report"}), said="it is still not repaired", turn="later"))
        try:
            async with Client(server.build(wiring.MODULES, {"service": "x"})) as client:
                await client.call_tool("complaints_report", {})
        finally:
            current_caller.reset(token)
        async with db.tx(gym) as c:
            assert (await drafts.current(c, play.me)).summary == "You already reported this (Water purifier: leaking). Shall I remind Suresh?"
    run(work())


def test_recent_shows_staff_only_their_own(gym, run, play):
    async def work():
        boss = Play(gym, "suresh")
        assert (await boss.report("water purifier", "leaking")).endswith("Shall I note this fault?")
        assert await boss.yes() == {"suresh": "Done. I have noted the fault. No vendor has been told yet. Name one, such as FitWorld or CoolCare, and I will ask them to repair it."}
        async with db.tx(gym) as c:
            assert not await complaints.recent(c, await people.at("console:ravi")) and len(await complaints.recent(c, boss.me)) == 1
    run(work())


@pytest.mark.parametrize("text", ["", "problem", "kharab", "Kharab ho gaya hai", "it is not ok", "haalagide", "ಹಾಳಾಗಿದೆ", "treadmill has a problem", "खराब है"])
def test_vague(text):
    assert rules.vague(text, "Treadmill 3")


@pytest.mark.parametrize("text", ["not working", "not starting", "belt", "awaaz aa rahi hai", "kelasa madtilla", "ಸ್ಟಾರ್ಟ್ ಆಗ್ತಿಲ್ಲ"])
def test_clear_enough(text):
    assert not rules.vague(text, "Treadmill 3")


@pytest.mark.parametrize("a, b, same", [
    ("not starting", "still dead", True), ("belt is torn", "the belt is torn and loose", True), ("noisy", "loud noise", True),
    ("not starting", "does not stop", False), ("not starting", "running too fast", False), ("motor is noisy", "motor is sparking", False),
    ("handle is loose", "handle gives shock", False), ("belt is torn", "belt is slipping badly", False)])
def test_the_same_fault_or_another(a, b, same):
    assert rules.same(a, b) == rules.same(b, a) == same
