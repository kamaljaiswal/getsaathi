"""A repair goes from one vendor to another: whose paper it is under, and who hears that they need not come."""
import pytest
from test_silence import do, pass_by, wake
from test_steps import saved
from test_vendor import everyone, told

from agentkit.messages import Outbound
from agentkit.sarvam.scripted import ScriptedChat
from agentkit.storage import db
from saathi.modules import complaints



async def booked(gym, *more):
    """FitWorld is to come on Tuesday, and an admin may ask BikeMitra instead."""
    t = await told(gym)
    for text in ("tuesday", "haan"):
        await t.say(text, "fitworld")
    t.app.agents["service"].model = lambda name: ScriptedChat(rules=[(r"working", ("complaints_fix", {"machine": "treadmill 3"})),
                                                                     (r"fitworld", ("complaints_ask", {"machine": "treadmill 3", "vendor": "FitWorld"})),
                                                                     (r".", ("complaints_ask", {"machine": "treadmill 3", "vendor": "BikeMitra"}))])
    t.app.router.rules.insert(0, (r"^ask|working", "service"))
    return t


def test_the_first_vendor_hears_that_they_need_not_come(gym, run):
    async def work():
        t = await booked(gym)
        [asked] = await t.say("ask BikeMitra to repair treadmill 3", "suresh")
        assert "I will tell FitWorld not to come. Shall I send it?" in asked
        assert not [m for m in t.sent if "not needed any more" in m.text]                  # nothing before the yes
        got = await everyone(t, "yes", "suresh")
        [off] = got["fitworld"]
        assert off.startswith("Hello FitWorld. This is from Pragati Gym. This repair is not needed any more: Treadmill 3") and off.endswith("Please do not come for it.")
        assert "Which day can you come?" in got["bikemitra"][0] and got["suresh"] == ["Done. I have written to BikeMitra. I have told FitWorld not to come."]
    run(work())


def test_asking_the_same_vendor_again_calls_nobody_off(gym, run):
    async def work():
        t = await booked(gym)
        before = (await saved(gym))[0]
        [asked] = await t.say("ask FitWorld to repair treadmill 3", "suresh")
        assert "not to come" not in asked
        got = await everyone(t, "yes", "suresh")
        now = (await saved(gym))[0]
        assert "not needed" not in " ".join(got["fitworld"]) and (now["contract"], now["covered"]) == (before["contract"], True)
    run(work())


def test_who_refused_is_not_told_again(gym, run):
    async def work():
        t = await booked(gym)
        await do(gym, "update complaint set status = 'refused'")
        assert "not to come" not in (await t.say("ask BikeMitra to repair treadmill 3", "suresh"))[-1]
        assert "fitworld" not in await everyone(t, "yes", "suresh")
    run(work())


def test_who_gets_no_messages_is_left_to_the_admin(gym, run):
    async def work():
        t = await booked(gym)
        await do(gym, "update vendor set messages_ok_at = null where name = 'FitWorld'")
        assert "FitWorld gets no messages from me, so please tell them not to come." in (await t.say("ask BikeMitra to repair treadmill 3", "suresh"))[-1]
        got = await everyone(t, "yes", "suresh")
        assert "fitworld" not in got and got["suresh"] == ["Done. I have written to BikeMitra."]
    run(work())


def test_the_new_vendor_does_not_inherit_the_warranty(gym, run):
    async def work():
        t = await booked(gym)
        assert (await saved(gym))[0]["covered"] is True
        for text in ("ask BikeMitra to repair treadmill 3", "yes"):
            await t.say(text, "suresh")
        now = (await saved(gym))[0]
        assert now["contract"] is None and now["covered"] is False
        await t.say("treadmill 3 is working now")
        [asked] = (await everyone(t, "yes", "ravi"))["suresh"]
        assert "BikeMitra" in asked and "warranty" not in asked and "AMC" not in asked
        assert (await everyone(t, "500 rupees", "suresh"))["suresh"] == ["Closed: Treadmill 3."]
    run(work())


def test_a_new_vendor_with_a_paper_of_their_own(gym, run):
    async def work():
        t = await booked(gym)
        await do(gym, "insert into contract (tenant, asset, vendor, kind, starts, ends, covers_rest) select a.tenant, a.id, v.id, 'amc', '2026-01-01', '2027-12-31', true"
                      " from asset a, vendor v where a.name = 'Treadmill 3' and v.name = 'BikeMitra'")
        assert "may charge" not in (await t.say("ask BikeMitra to repair treadmill 3", "suresh"))[-1]
        await t.say("yes", "suresh")
        now = (await saved(gym))[0]
        async with db.tx(gym) as c:
            theirs = await db.one(c, "select k.id from contract k join vendor v on v.id = k.vendor where v.name = 'BikeMitra' and k.asset = %s", now["asset"])
        assert (now["contract"], now["covered"]) == (theirs["id"], True)
    run(work())


@pytest.mark.parametrize("certain, words", [(True, "did not get my message"), (False, "may not have got my message")])
def test_that_message_did_not_arrive(gym, run, certain, words):
    """The admin must call the first one. The new vendor's repair stays as it is."""
    async def work():
        t = await booked(gym)
        for text in ("ask BikeMitra to repair treadmill 3", "yes"):
            await t.say(text, "suresh")
        [off] = [m for m in t.sent if "not needed any more" in m.text]
        async with db.tx(gym) as c:
            out = await complaints.not_told(c, off, certain)
        assert [(o.to, o.text) for o in out] == [("console:suresh", f"FitWorld {words} that they need not come for Treadmill 3. Please call them.")]
        assert isinstance(out[0], Outbound) and (await saved(gym))[0]["status"] == "told"
    run(work())


@pytest.mark.parametrize("answer", ["yes", "no"])
@pytest.mark.parametrize("reminded", [False, True])
def test_the_wait_begins_when_the_price_is_answered(gym, run, answer, reminded):
    """The admin took five hours to answer: that is not the vendor's silence."""
    async def work():
        t = await told(gym)
        await do(gym, "update contract set ends = ends + 4000")          # no renewal question in the way
        if reminded:
            await pass_by(gym, 4)
            assert [who for who, _ in await wake(t)] == ["fitworld"]
        for text in ("the belt will cost Rs 1500", "yes"):
            await t.say(text, "fitworld")
        await pass_by(gym, 5)
        assert "fitworld" in await everyone(t, answer, "suresh")
        assert (await saved(gym))[0]["quote_ok"] is (answer == "yes")
        assert await wake(t) == []
        await pass_by(gym, 4)
        assert [who for who, _ in await wake(t)] == ["fitworld"]         # they are still reminded in their time
    run(work())
