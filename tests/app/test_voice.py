"""The voice agent's side: who is calling, and what a vendor can do on the line. No call is made."""
import pytest

from agentkit import passes
from agentkit.identity import Caller
from agentkit.storage import db
from saathi.app import voice as voice_side

from tests_panel import begin, browser, last_to, make, site, work_off  # noqa: F401

KEY = {"Authorization": "Bearer a stand-in key"}
VENDOR, STAFF, OTHER = "911111111111", "919100000001", "919100000009"       # none of these can be a real phone


@pytest.fixture
def voice(site, monkeypatch):  # noqa: F811
    monkeypatch.setenv("VOICE_TOOL_KEY", "a stand-in key")
    monkeypatch.setenv("WHATSAPP_ALLOWED", f"{VENDOR},{STAFF}")


async def ring(b, tenant, number):
    """The sample's addresses are made up words; give two of them numbers for the test."""
    await make(tenant, "update vendor set address = %s where name = 'FitWorld'", f"whatsapp:{VENDOR}")
    await make(tenant, "update person set address = %s where name = 'Ravi'", f"whatsapp:{STAFF}")
    return (await b.post("/voice/caller", json={"number": f"+{number}"}, headers=KEY)).json()


async def logged(tenant, kind):
    async with db.tx(tenant) as c:
        row = await db.one(c, "select count(*) as n from activity where kind = %s and detail ->> 'by' = 'voice'", kind)
    return row["n"]


def test_who_is_calling(voice, run):
    async def work():
        async with browser() as b:
            t = await begin(b)
            firm = await ring(b, t, VENDOR)
            assert (firm["role"], firm["name"], firm["open"]) == ("vendor", "FitWorld", "Treadmill 3: not starting")
            ravi = await ring(b, t, STAFF)
            assert (ravi["role"], ravi["name"]) == ("staff", "Ravi") and "Treadmill 3" in ravi["open"] and "₹" not in ravi["open"]
            assert (await ring(b, t, OTHER))["role"] == "unknown"
            refused = await b.post("/voice/visit_day", json={"pass": ravi["pass"], "day": "tomorrow"}, headers=KEY)
            assert refused.status_code == 403
    run(work())


def test_what_we_have(voice, run):
    async def work():
        async with browser() as b:
            t = await begin(b)
            ask = lambda token, **said: b.post("/voice/things", json={"pass": token} | said, headers=KEY)  # noqa: E731
            token = (await ring(b, t, STAFF))["pass"]
            assert (await ask(token)).json()["say"] == "There are 18 things on record. Broken now: Treadmill 3."
            one = (await ask(token, machine="treadmill 1")).json()["say"]
            assert one.startswith("Treadmill 1, ") and "ended" in one and "₹" not in one
            assert (await ask((await ring(b, t, VENDOR))["pass"])).status_code == 403
    run(work())


def test_staff_report_a_fault(voice, run):
    async def work():
        async with browser() as b:
            t = await begin(b)
            token = (await ring(b, t, STAFF))["pass"]

            async def tell(**said):
                return (await b.post("/voice/report", json={"pass": token} | said, headers=KEY)).json()

            async def count():
                async with db.tx(t) as c:
                    return (await db.one(c, "select count(*) as n from complaint"))["n"]

            assert (await tell(machine="treadmill", problem="belt is torn"))["say"].startswith("Which")
            assert (await tell(machine="treadmill 1"))["say"] == "What is wrong with Treadmill 1?"
            fault = {"machine": "treadmill 1", "problem": "belt is torn"}
            asked = await tell(**fault, yes="yes")                          # a yes before the question saves nothing
            assert asked["done"] is False and asked["say"].endswith("?") and asked["draft"] and await count() == 1
            assert (await tell(**fault, draft=asked["draft"]))["done"] is False and await count() == 1
            assert (await tell(draft=token, yes="yes"))["done"] is False    # a pass is not a slip
            saved = await tell(draft=asked["draft"], yes="yes")
            assert saved["done"] is True and saved["say"].startswith("Done.") and await count() == 2
            again = await tell(draft=asked["draft"], yes="yes")             # said twice, saved once
            assert again["done"] is False and "already" in again["say"] and await count() == 2
            assert await logged(t, "complaints.report") == 1
            firm = (await ring(b, t, VENDOR))["pass"]
            assert (await b.post("/voice/report", json={"pass": firm} | fault, headers=KEY)).status_code == 403
            assert (await b.post("/voice/report", json={"pass": asked["draft"]} | fault, headers=KEY)).status_code == 403
            await work_off()
    run(work())


def test_danger_told_on_a_call(voice, run):
    async def work():
        async with browser() as b:
            t = await begin(b)
            token = (await ring(b, t, STAFF))["pass"]
            said = {"pass": token, "machine": "treadmill 1", "problem": "smoke is coming out"}
            for _ in range(2):
                reply = (await b.post("/voice/report", json=said, headers=KEY)).json()
                assert reply["say"].startswith("Please stop using it") and reply["done"] is False
            async with db.tx(t) as c:
                sent = await db.one(c, "select count(*) as n from outbound where source like 'voice:danger:%%' and urgent")
            assert "smoke" in await last_to(t, "suresh")
            async with db.tx(t) as c:
                twice = await db.one(c, "select count(distinct source) as n from outbound where source like 'voice:danger:%%'")
            assert twice["n"] == 1
    run(work())


def test_a_vendor_names_a_day(voice, run):
    async def work():
        async with browser() as b:
            t = await begin(b)
            token = (await ring(b, t, VENDOR))["pass"]
            post = lambda name, **said: b.post(f"/voice/{name}", json={"pass": token} | said, headers=KEY)  # noqa: E731
            assert (await post("visit_day", day="soon")).json() == {"done": False, "say": "Which day can you come?"}
            assert (await post("visit_day", day="tomorrow", machine="bench press")).json()["done"] is False
            booked = (await post("visit_day", day="Mangalwar", at="11 am")).json()
            assert booked["done"] is True and booked["say"].startswith("Noted for Tuesday ") and " at 11 am. " in booked["say"]
            async with db.tx(t) as c:
                got = await db.one(c, "select status, extract(isodow from visit_day) as weekday, visit_time from complaint")
            assert (got["status"], got["weekday"], got["visit_time"].hour) == ("visit", 2, 11)
            assert await logged(t, "complaints.visit") == 1
            await work_off()
            assert "FitWorld will come for Treadmill 3" in await last_to(t, "ravi") or "Treadmill 3" in await last_to(t, "suresh")
    run(work())


def test_not_ours(voice, run):
    async def work():
        async with browser() as b:
            t = await begin(b)
            assert (await b.post("/voice/caller", json={"number": VENDOR})).status_code == 401
            old = passes.make(voice_side.pass_key(), -1, t=t, i=1, r="vendor")
            forged = passes.make("a stand-in key", 60, t=t, i=1, r="vendor")             # without this server's part
            for token in (old, forged, "nonsense", "ಅ.b"):
                assert (await b.post("/voice/visit_refused", json={"pass": token}, headers=KEY)).status_code == 403
    run(work())


def test_off_without_a_key(site, run, monkeypatch):  # noqa: F811
    monkeypatch.delenv("VOICE_TOOL_KEY", raising=False)

    async def work():
        async with browser() as b:
            await begin(b)
            assert (await b.post("/voice/caller", json={"number": VENDOR}, headers=KEY)).status_code == 404
    run(work())


def test_the_greeting_is_by_name_and_about_their_work():
    def who(role, language):
        return Caller(1, 1, "Asha", role, "", language)

    assert voice_side.greeting(who("staff", "en"), []) == "Hello Asha, Saathi here. How can I help?"
    assert "Pump 2 is still open" in voice_side.greeting(who("staff", "en"), ["Pump 2: leaking, told"])
    assert "2 things are still open" in voice_side.greeting(who("manager", "en"), ["Pump 2: leaking", "Fan: noisy"])
    assert "Which day can you come?" in voice_side.greeting(who("vendor", "en"), ["Pump 2: leaking"])
    assert voice_side.greeting(who("staff", "hi"), ["Pump 2: leaking"]).startswith("नमस्ते Asha")
    assert voice_side.greeting(who("vendor", "kn"), []).startswith("ನಮಸ್ಕಾರ Asha")
    assert voice_side.greeting(who("staff", "ta"), []).startswith("Hello Asha")      # not written yet: English


def test_a_yes_that_names_another_machine(voice, run):
    """"Yes, but bike 1", after a question about bike 2: bike 2 was saved."""
    async def work():
        async with browser() as b:
            t = await begin(b)
            token = (await ring(b, t, STAFF))["pass"]

            async def tell(**said):
                return (await b.post("/voice/report", json={"pass": token} | said, headers=KEY)).json()

            async def faults():
                async with db.tx(t) as c:
                    return [r["name"] for r in await db.rows(c, "select a.name from complaint x join asset a on a.id = x.asset where a.tag like 'CB%%'")]

            asked = await tell(machine="exercise bike 2", problem="pedal is loose")
            other = await tell(machine="exercise bike 1", problem="pedal is loose", draft=asked["draft"], yes="yes")
            assert other["done"] is False and other["say"].startswith("Exercise bike 1: pedal is loose.") and await faults() == []
            assert (await tell(machine="exercise bike 1", draft=other["draft"], yes="Haan."))["done"] is True and await faults() == ["Exercise bike 1"]
            asked = await tell(machine="exercise bike 2", problem="seat is torn")       # the same one, in other words, is still a yes
            assert (await tell(machine="bike 2", draft=asked["draft"], yes="हाँ"))["done"] is True and len(await faults()) == 2
            asked = await tell(machine="treadmill 1", problem="belt is torn")
            assert (await tell(draft=asked["draft"], yes="yes, but bike 1"))["done"] is False
    run(work())


@pytest.mark.parametrize("day, at, hour", [("tomorrow at 4 pm", "", " at 4 pm"), ("tomorrow", "चार बजे", " at 4 pm"), ("tomorrow", "4", " at 4 pm"), ("Wednesday morning", "9", " at 9 am"),
                                           ("tomorrow at 4 pm", "5 pm", " at 5 pm"), ("tomorrow", "in the evening", "")])
def test_the_hour_is_not_lost(voice, run, day, at, hour):
    async def work():
        async with browser() as b:
            token = (await ring(b, await begin(b), VENDOR))["pass"]
            got = (await b.post("/voice/visit_day", json={"pass": token, "day": day, "at": at}, headers=KEY)).json()
            assert got["done"] is True and f" December{hour}. I have" in got["say"]
    run(work())
