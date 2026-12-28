"""An admin on a call has a vendor asked to repair what is reported. No call is made."""
import pytest

from agentkit.storage import db
from saathi.app import names, voice as voice_side, voice_report
from saathi.modules.complaints.ask import _says_more, names_nobody

from test_voice import KEY, STAFF, VENDOR, logged, ring, voice  # noqa: F401
from tests_panel import begin, browser, make, site, work_off  # noqa: F401

ADMIN = "919100000002"           # cannot be a real phone
QUESTION = ("Treadmill 1 is not under FitWorld's warranty or AMC, so they may charge. FitWorld will get this message: "
            "\"Treadmill 1 needs a repair: not working. Ask for Ravi when you come. Which day can you come?\" Shall I send it?")


class Line:
    """Suresh, Ravi and FitWorld on the phone; Treadmill 1 is reported by Ravi and nobody was told."""
    def __init__(self, b, t):
        self.b, self.t = b, t

    async def open(self, monkeypatch, report=True):
        monkeypatch.setenv("WHATSAPP_ALLOWED", f"{VENDOR},{STAFF},{ADMIN}")
        await make(self.t, "update person set address = %s where name = 'Suresh'", f"whatsapp:{ADMIN}")
        self.ravi, self.firm = [(await ring(self.b, self.t, n))["pass"] for n in (STAFF, VENDOR)]
        self.me = (await ring(self.b, self.t, ADMIN))["pass"]
        if report:
            fault = {"machine": "treadmill 1", "problem": "not working"}
            first = await self.say("report", self.ravi, **fault)
            assert (await self.say("report", self.ravi, **fault, draft=first["draft"], yes="yes"))["done"] is True
        return self

    async def say(self, tool, who=None, **said):
        return (await self.b.post(f"/voice/{tool}", json={"pass": who or self.me} | said, headers=KEY)).json()

    async def ask(self, **said):
        return await self.say("ask_vendor", **said)

    async def sent(self):
        """Who was written to by this step, and what."""
        async with db.tx(self.t) as c:
            return [(r["recipient"], r["text"]) for r in await db.rows(
                c, "select recipient, body ->> 'text' as text from outbound where source like 'voice:ask:%%' order by id")]

    async def stands(self):
        async with db.tx(self.t) as c:
            return await db.one(c, "select x.status, v.name from complaint x left join vendor v on v.id = x.vendor join asset a on a.id = x.asset where a.name = 'Treadmill 1' order by x.id desc limit 1")


@pytest.fixture
def call(voice, run, monkeypatch):  # noqa: F811
    def on(work, **how):
        async def whole():
            async with browser() as b:
                await work(await Line(b, await begin(b)).open(monkeypatch, **how))
        run(whole())
    return on


def test_the_vendor_is_asked_after_a_yes_and_once(call):
    async def work(x):
        first = await x.ask(machine="treadmill 1", vendor="Fit World", yes="yes")        # a yes before the question sends nothing
        assert first["done"] is False and first["say"] == QUESTION and first["draft"]
        assert (await x.ask(machine="treadmill 1", draft=first["draft"]))["done"] is False
        assert (await x.ask(machine="treadmill 1", draft=x.me, yes="yes"))["done"] is False       # a pass is not a slip
        assert await x.sent() == [] and (await x.stands())["status"] == "open"
        done = await x.ask(machine="treadmill 1", draft=first["draft"], yes="yes")
        assert done["done"] is True and done["say"] == "Done. Treadmill 1: I have written to FitWorld."
        assert await x.stands() == {"status": "told", "name": "FitWorld"}
        assert await x.ask(draft=done["draft"], yes="yes") == done                       # "yes ... yes, send it"
        [(to, text), (admin, _)] = await x.sent()
        assert (to, admin) == (f"whatsapp:{VENDOR}", f"whatsapp:{ADMIN}")
        assert text == "Hello FitWorld. This is from Pragati Gym. Treadmill 1 (T1, RunWell R7) needs a repair: not working. Ask for Ravi when you come. Which day can you come?"
        assert await logged(x.t, "complaints.ask") == 1
        again = await x.ask(machine="treadmill 1")                                       # a new wish later is a new question
        assert again["done"] is False and "still needs a repair" in again["say"] and len(await x.sent()) == 2
    call(work)


def test_the_agent_cannot_say_yes_for_them(call, monkeypatch):
    """It called twice in one breath: the question, and a yes that nobody had said."""
    async def work(x):
        monkeypatch.setattr(voice_side, "SOONEST", 5)
        first = await x.ask(machine="treadmill 1")
        for _ in range(2):
            first = await x.ask(machine="treadmill 1", draft=first["draft"], yes="yes")
            assert first["done"] is False and first["say"] == QUESTION and first["draft"]
        assert await x.sent() == []
        now = voice_side.time.time()
        monkeypatch.setattr(voice_side.time, "time", lambda: now + 6)
        assert (await x.ask(machine="treadmill 1", draft=first["draft"], yes="yes"))["done"] is True
    call(work)


@pytest.mark.parametrize("vendor", ["", "the AMC vendor", "warranty company", "Fitworld", "fit world"])
def test_whoever_had_it_last_is_meant(call, vendor):
    async def work(x):
        assert (await x.ask(machine="treadmill 1", vendor=vendor))["say"] == QUESTION
    call(work)


def test_a_yes_is_only_for_what_was_asked(call):
    async def work(x):
        first = await x.ask(machine="treadmill 1")
        for other in ({"vendor": "CoolCare"}, {"vendor": "Sharma Services"}, {"machine": "treadmill 2"}, {"machine": "grind mill 3"}, {"note": "come before noon"}):
            got = await x.ask(draft=first["draft"], yes="yes", **other)
            assert got["done"] is False, other
        assert await x.sent() == []
        cool = await x.ask(draft=first["draft"], vendor="CoolCare")                      # "no, CoolCare": still about Treadmill 1
        assert "CoolCare will get this message: \"Treadmill 1 needs a repair" in cool["say"]
        noted = await x.ask(draft=cool["draft"], note="come before noon")
        assert "Suresh adds: 'come before noon'." in noted["say"]
        assert (await x.ask(draft=noted["draft"], yes="haan"))["done"] is True
        assert (await x.stands())["name"] and "come before noon" in (await x.sent())[0][1]
    call(work)


def test_what_cannot_be_sent_is_said(call):
    async def work(x):
        assert (await x.ask(machine="treadmill 1", vendor="Fitwell"))["say"] == (
            "No vendor was told yet. I do not find Fitwell. Which vendor shall I ask to repair Treadmill 1? FitWorld, CoolCare or BikeMitra?")
        assert (await x.ask(machine="treadmill 2"))["say"].startswith("No vendor was told yet. Nothing about Treadmill 2 waits for a vendor.")
        await make(x.t, "update vendor set messages_ok_at = null where name = 'FitWorld'")
        got = await x.ask(machine="treadmill 1")
        assert got["done"] is False and got["draft"] == "" and "please call them" in got["say"]
        assert await x.sent() == []
    call(work)


def test_only_an_admin(call):
    async def work(x):
        assert await x.say("ask_vendor", x.ravi, machine="treadmill 1") == {"done": False, "say": "Only an admin can ask a vendor. No vendor was told.", "draft": ""}
        assert (await x.b.post("/voice/ask_vendor", json={"pass": x.firm, "machine": "treadmill 1"}, headers=KEY)).status_code == 403
        assert (await x.b.post("/voice/ask_vendor", json={"pass": x.me, "machine": "treadmill 1"})).status_code == 401
        first = await x.ask(machine="treadmill 1")
        assert (await x.say("ask_vendor", x.ravi, draft=first["draft"], yes="yes"))["done"] is False
        await make(x.t, "update person set role = 'staff', owner = false where name = 'Suresh'")         # no longer an admin, in the middle of the call
        assert (await x.ask(draft=first["draft"], yes="yes"))["done"] is False and await x.sent() == []
    call(work)


def test_a_vendor_in_other_letters(call, monkeypatch):
    async def english(text, language):
        return {"फिटवर्ल्ड": "Fit World."}[text]
    monkeypatch.setattr(names, "into_english", english)

    async def work(x):
        assert (await x.ask(machine="treadmill 1", vendor="फिटवर्ल्ड"))["say"] == QUESTION
    call(work)


def test_joining_a_report_does_not_sound_as_if_a_vendor_knows(call):
    """Suresh was added to Ravi's report, and then heard "no update from FitWorld yet"."""
    async def work(x):
        fault = {"machine": "treadmill 1", "problem": "not working"}
        first = await x.say("report", **fault)
        assert "Shall I add you to it?" in first["say"]
        assert (await x.say("report", draft=first["draft"], yes="yes"))["say"] == "Done. I have added you to it. No vendor has been told yet."
        told = await x.ask(machine="treadmill 1")
        assert (await x.ask(draft=told["draft"], yes="yes"))["done"] is True
        first = await x.say("report", **fault)
        assert "No vendor" not in (await x.say("report", draft=first["draft"], yes="yes"))["say"]
    call(work)


STAFF_HEARS = "No vendor has been told yet: only an admin can ask one."


def test_staff_hear_that_no_vendor_was_called(call):
    """Ravi: "It is not working. Can you call the vendor?" He heard only that Suresh was told."""
    async def work(x):
        fault = {"machine": "treadmill 1", "problem": "not working"}
        first = await x.say("report", x.ravi, **fault)
        assert "No vendor" not in first["say"]                                           # the question stays short
        done = await x.say("report", x.ravi, draft=first["draft"], yes="yes")
        assert done["say"] == f"Done. Treadmill 1: I have noted the fault and told Suresh. {STAFF_HEARS}"
        assert await x.say("report", x.ravi, draft=first["draft"], yes="yes") == done    # "yes ... yes"
        told = await x.ask(machine="treadmill 1")
        assert (await x.ask(draft=told["draft"], yes="yes"))["done"] is True
        late = await x.say("report", x.ravi, draft=first["draft"], yes="yes")            # Suresh has asked FitWorld by now
        assert late["done"] is True and "No vendor" not in late["say"]
    call(work, report=False)


def test_staff_who_remind_hear_it_too(call, monkeypatch):
    monkeypatch.setattr(voice_report, "TWICE", "0 seconds")      # the first report was some time ago

    async def work(x):
        first = await x.say("report", x.ravi, machine="treadmill 1", problem="not working")
        done = await x.say("report", x.ravi, draft=first["draft"], yes="yes")
        assert done["done"] is True and done["say"].endswith(STAFF_HEARS) and done["say"].count("No vendor") == 1
    call(work)


def test_staff_do_not_hear_it_if_the_vendor_was_told(call):
    """Treadmill 3 is under FitWorld's AMC: FitWorld hears of it at once."""
    async def work(x):
        await make(x.t, "update complaint set status = 'closed' where asset = (select id from asset where name = %s)", "Treadmill 3")
        first = await x.say("report", x.ravi, machine="treadmill 3", problem="makes a noise")
        assert "Shall I tell FitWorld?" in first["say"]
        assert (await x.say("report", x.ravi, draft=first["draft"], yes="yes"))["say"] == "Done. Treadmill 3: I have told FitWorld."
    call(work, report=False)


def test_an_admin_hears_it_once(call):
    async def work(x):
        first = await x.say("report", machine="treadmill 1", problem="not working")
        say = (await x.say("report", draft=first["draft"], yes="yes"))["say"]
        assert say.count("No vendor has been told yet") == 1 and "only an admin" not in say
    call(work, report=False)


@pytest.mark.parametrize("note, more", [
    ("Connect the AMC vendor, come and fix the Treadmill 1", False), ("can you get the service company to come", False),
    ("we would take an AMC", True), ("come before noon", True), ("bring a new belt", True)])
def test_the_wish_itself_is_no_note(note, more):
    assert _says_more(note, "Treadmill 1 T1 by the window FitWorld not working") is more


def test_nobody_is_named():
    assert names_nobody("the AMC vendor") and names_nobody("") and not names_nobody("FitWorld") and not names_nobody("Sharma Services")
