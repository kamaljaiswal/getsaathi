"""An admin gives a vendor's number in the chat. No number here is real."""
import pytest
from test_signin import FIRM, NOBODY, RAVI, SURESH, UNLISTED
from test_steps import CHAT, ROUTES, Talk

from agentkit.channels import whatsapp
from agentkit.sarvam.scripted import ScriptedChat, ScriptedRouter
from agentkit.storage import db
from saathi.app import numbers, wiring
from saathi.modules import vendors


class Watching(ScriptedRouter):
    seen: list = []

    async def decide(self, text, questions):
        self.seen.append(text)
        return await super().decide(text, questions)


@pytest.fixture
def phones(gym, monkeypatch):
    monkeypatch.setenv("WHATSAPP_ALLOWED", ",".join([SURESH, RAVI, FIRM, NOBODY]))
    return gym


async def begin(gym):
    Watching.seen = []
    async with db.tx(gym) as c:
        await c.execute("update vendor set address = null, messages_ok_at = null where name = 'FitWorld'")
        await c.execute("update person set address = 'whatsapp:' || %s where name = 'Priya'", (RAVI,))
    return Talk(await wiring.build(lambda: ScriptedChat(rules=CHAT), Watching(ROUTES)))


async def fitworld(gym):
    async with db.tx(gym) as c:
        return next(v for v in await vendors.everyone(c) if v.name == "FitWorld")


@pytest.mark.parametrize("words", [f"FitWorld's number is +{FIRM}", f"fitworld phone {FIRM[2:7]} {FIRM[7:]}", f"FitWorld: phone number +{FIRM}", f"fitworld {FIRM}"])
def test_a_number_and_their_consent(phones, run, words):
    async def work():
        t = await begin(phones)
        [asked] = await t.say(words, "suresh")
        assert asked == f"FitWorld, on the number ending {FIRM[-4:]}: have they agreed to get messages from me? I will save it after your yes."
        assert (await fitworld(phones)).address is None
        assert (await t.say("yes", "suresh"))[0].startswith("Saved. FitWorld gets messages from me now.")
        v = await fitworld(phones)
        assert v.address == f"whatsapp:{FIRM}" and v.messages_ok and not v.calls_ok
        assert not [x for x in Watching.seen if FIRM[2:] in x.replace(" ", "")]                  # no model read it
        kept = await t.app.graph.aget_state({"configurable": {"thread_id": f"{phones}:{(await people_id(phones))}"}})
        assert not [m for m in kept.values["messages"] if FIRM[2:] in m.text.replace(" ", "")]
    run(work())


async def people_id(gym):
    async with db.tx(gym) as c:
        return (await db.one(c, "select id from person where name = 'Suresh'"))["id"]


def test_without_consent_nothing_is_saved(phones, run):
    async def work():
        t = await begin(phones)
        await t.say(f"FitWorld's number is {FIRM}", "suresh")
        assert "not saved the number" in (await t.say("no", "suresh"))[0]
        assert (await fitworld(phones)).address is None
    run(work())


def test_which_vendor(phones, run):
    async def work():
        t = await begin(phones)
        assert "Whose number is it?" in (await t.say(f"save this number {FIRM}", "suresh"))[0]
        assert "FitWorld, on the number ending" in (await t.say("fitworld", "suresh"))[0]
    run(work())


@pytest.mark.parametrize("who, words, answer", [
    ("suresh", f"FitWorld's number is {UNLISTED}", "not on the approved list"), ("ravi", f"FitWorld's number is {FIRM}", numbers.ONLY_ADMIN),
    ("suresh", f"Ravi's number is {NOBODY}", numbers.PAGE), ("suresh", f"FitWorld numbers {FIRM} and {NOBODY}", numbers.ONE),
    ("suresh", f"FitWorld's number is {RAVI}", "already one of your people's")])
def test_what_is_refused(phones, run, who, words, answer):
    async def work():
        t = await begin(phones)
        if RAVI in words:
            async with db.tx(phones) as c:
                await c.execute("update person set address = 'whatsapp:' || %s where name <> 'Suresh' and name <> 'Ravi' and id = (select max(id) from person)", (RAVI,))
                if not await db.one(c, "select 1 from person where address = 'whatsapp:' || %s", RAVI):
                    await c.execute("insert into person (tenant, name, role, address) values (%s, 'Meena', 'staff', 'whatsapp:' || %s)", (phones, RAVI))
        assert answer in " ".join(await t.say(words, who)) and (await fitworld(phones)).address is None
    run(work())


def test_a_made_up_place_takes_none(phones, run):
    async def work():
        t = await begin(phones)
        async with db.tx(phones) as c:
            made_up = await db.one(c, "select visitor from tenant where id = %s", phones)
        assert made_up["visitor"] is None
        numbers.team._made_up, was = _yes, numbers.team._made_up
        try:
            assert "made-up place" in (await t.say(f"FitWorld's number is {FIRM}", "suresh"))[0]
        finally:
            numbers.team._made_up = was
    run(work())


async def _yes(c, tenant):
    return True


@pytest.mark.parametrize("words", [f"the serial number is {FIRM}", f"invoice {FIRM}", "T3 is not starting", "it cost 1500"])
def test_other_numbers_are_left_alone(phones, run, words):
    async def work():
        t = await begin(phones)
        await t.say(words, "suresh")
        assert words in Watching.seen
    run(work())


def test_a_shared_contact_reads_like_words():
    m = {"id": "x", "from": SURESH, "type": "contacts", "contacts": [{"name": {"formatted_name": "FitWorld"}, "phones": [{"phone": f"+{FIRM}", "wa_id": FIRM}]}]}
    got = whatsapp._one(m)
    assert (got.kind, got.text) == ("text", f"FitWorld: phone number +{FIRM}")
    assert whatsapp._one({**m, "contacts": [{"name": {}}]}).kind == "other"


@pytest.mark.parametrize("words", ["What is FitWorld contact number", "fit world's phone", "contact of FitWorld please", "FitWorld ka number do", "FitWorld ka phone number kya hai?"])
def test_an_admin_asks_for_a_number(phones, run, words):
    async def work():
        t = await begin(phones)
        async with db.tx(phones) as c:
            await c.execute("update vendor set address = 'whatsapp:' || %s where name = 'FitWorld'", (FIRM,))
        assert await t.say(words, "suresh") == [f"FitWorld's number is +{FIRM}"]
        assert await t.say(words, "ravi") == [numbers.NOT_FOR_STAFF]
        assert words not in Watching.seen                # code answers: no model is asked
        kept = await t.app.graph.aget_state({"configurable": {"thread_id": f"{phones}:{(await people_id(phones))}"}})
        assert numbers.HIDDEN in kept.values["messages"][-1].text and not [m for m in kept.values["messages"] if FIRM in m.text]
    run(work())


def test_no_number_and_a_made_up_one(phones, run):
    async def work():
        t = await begin(phones)
        assert (await t.say("FitWorld's number?", "suresh"))[0].startswith("I have no number for FitWorld.")
        async with db.tx(phones) as c:
            await c.execute("update vendor set address = 'web:x:fitworld' where name = 'FitWorld'")
        assert "no real number" in (await t.say("FitWorld's number?", "suresh"))[0]
    run(work())


@pytest.mark.parametrize("words", ["contact FitWorld", "please phone FitWorld", "FitWorld's number is wrong", "how many number of repairs by FitWorld", "is FitWorld on whatsapp",
                                   "change FitWorld number", "send my number to FitWorld", "ask FitWorld to fix T3", "number of FitWorld and CoolCare", "what is the contact number"])
def test_it_is_about_something_else(phones, run, words):
    async def work():
        t = await begin(phones)
        await t.say(words, "suresh")
        assert words in Watching.seen
    run(work())


def test_no_translator_reads_a_number(run, monkeypatch):
    from agentkit.identity import Caller
    from agentkit.messages import Outbound
    from saathi.app import speaking
    read = []

    async def translate(text, *_):
        read.append(text)
        return text

    async def who(*_):
        return Caller(1, 1, "Suresh", "manager", "web:x:suresh", "hi")

    async def none(*_):
        return set()
    monkeypatch.setattr(speaking, "_who", who)
    monkeypatch.setattr(speaking, "_on_record", none)
    said = run(speaking.Speaker(translate).words(1, Outbound("web:x:suresh", f"FitWorld's number is +{FIRM}"), False))
    assert read and FIRM not in read[0] and said.text.endswith(f"+{FIRM}")
