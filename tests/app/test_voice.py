"""The voice agent's side: who is calling, and what a vendor can do on the line. No call is made."""
import re
from decimal import Decimal

import pytest

from agentkit import passes
from agentkit.identity import Caller
from agentkit.storage import db
from saathi.app import calls, names, tongues, voice as voice_side, voice_report, web
from saathi.modules import complaints, people

from tests_panel import begin, browser, last_to, make, site, work_off  # noqa: F401

KEY = {"Authorization": "Bearer a stand-in key"}
VENDOR, STAFF, OTHER = "911111111111", "919100000001", "919100000009"       # none of these can be a real phone


@pytest.fixture
def voice(site, monkeypatch):  # noqa: F811
    monkeypatch.setenv("VOICE_TOOL_KEY", "a stand-in key")
    monkeypatch.setenv("WHATSAPP_ALLOWED", f"{VENDOR},{STAFF}")
    monkeypatch.setattr(voice_side, "SOONEST", 0)                               # the tests answer at once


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


def test_an_admin_hears_costs_and_nobody_else(voice, run, monkeypatch):
    """"How much did we spend on repairs this year?", asked by the admin, was sent to WhatsApp."""
    monkeypatch.setattr(web, "HISTORY", True)

    async def work():
        async with browser() as b:
            t = await begin(b)
            async with db.tx(t) as c:
                boss = next(p for p in await people.managers(c) if p.name == "Suresh")
                year = (await db.today(c)).year
                paid = (await db.one(c, "select coalesce(sum(amount), 0) as n from complaint where status = 'closed' and extract(year from closed_at) = %s", year))["n"]
            admin = passes.make(voice_side.pass_key(), 60, t=t, i=boss.id, r="manager")
            staff = (await ring(b, t, STAFF))["pass"]

            async def ask(token, **said):
                return (await b.post("/voice/things", json={"pass": token} | said, headers=KEY)).json()["say"]

            this_year = await ask(admin, machine="costs, this year")
            home = (await b.get("/api/home")).json()["figures"]
            assert this_year.startswith(f"{complaints.rupees(paid)} is on record for ") and float(paid) == home["spent"] and f"this year ({year})" in this_year
            in_all = await ask(admin, machine="Costs, all time")
            assert await ask(admin, machine="costs") == in_all
            assert in_all.startswith(f"Total on record: {complaints.rupees(Decimal(str(home['total'])))}. Purchase ")
            assert (await ask(admin, machine="costs, all time, treadmill 1")).startswith("Total on record of Treadmill 1: ")
            assert " of Treadmill 1 this year" in await ask(admin, machine="costs, treadmill 1, this year")
            assert "Which month or year" in await ask(admin, machine="costs, since the monsoon")
            assert await ask(admin, machine="costs, this year, grind mill 3") == "I do not find grind mill 3 in the records."
            assert (await ask(admin, machine="costs, this year, treadmill")).startswith("Which one: Treadmill 1 or ")
            assert "nothing was spent" in await ask(admin, machine="costs, 2020")
            for said in ("costs", "costs, this year", "cost, all time, treadmill 1"):
                assert await ask(staff, machine=said) == "Costs and figures are told to admins only."
            for heard in (this_year, in_all):
                assert len(heard.split()) < 60
    run(work())


def test_who_reported_it(voice, run):
    async def work():
        async with browser() as b:
            t = await begin(b)
            token = (await ring(b, t, STAFF))["pass"]
            say = (await b.post("/voice/things", json={"pass": token, "machine": "treadmill 3"}, headers=KEY)).json()["say"]
            assert "It is reported broken. Ravi reported it on " in say and "Now: FitWorld was told, no day given yet." in say and "₹" not in say
    run(work())


def test_staff_report_a_fault(voice, run, monkeypatch):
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
            for more in ({"draft": asked["draft"]}, {"machine": "treadmill 1", "draft": asked["draft"]}, {"machine": "treadmill 1"}, {}):
                assert await tell(**more, yes="yes") == saved and await count() == 2        # "yes ... yes, tell them": saved once, answered the same
            other = await tell(machine="treadmill 2", problem="screen is dark", yes="yes")
            assert other["done"] is False and other["say"].startswith("Treadmill 2: ") and await count() == 2
            monkeypatch.setattr(voice_report, "TWICE", "0 seconds")
            again = await tell(draft=asked["draft"], yes="yes")             # much later it is a new wish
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
            assert (await post("visit_day", day="soon")).json() == {"done": False, "say": "Which day can you come?", "draft": ""}
            assert (await post("visit_day", day="tomorrow", machine="bench press")).json()["done"] is False
            asked = (await post("visit_day", day="Mangalwar", at="11 am")).json()
            assert asked["done"] is False and " You will come on Tuesday, " in asked["say"] and " at 11 am. Is that right?" in asked["say"]
            assert (await post("visit_day", yes="yes")).json()["done"] is False                      # a yes with no slip saves nothing
            other = (await post("visit_day", day="Mangalwar", at="5 pm", yes="yes", draft=asked["draft"])).json()
            assert other["done"] is False and " at 5 pm. Is that right?" in other["say"]             # another hour is asked first
            assert await logged(t, "complaints.visit") == 0
            assert (await post("visit_day", day="Mangalwar", at="11 am", yes="हाँ", draft=asked["draft"])).json()["done"] is True
            async with db.tx(t) as c:
                got = await db.one(c, "select status, extract(isodow from visit_day) as weekday, visit_time from complaint")
            assert (got["status"], got["weekday"], got["visit_time"].hour) == ("visit", 2, 11)
            assert await logged(t, "complaints.visit") == 1
            await work_off()
            assert "FitWorld will come for Treadmill 3" in await last_to(t, "ravi") or "Treadmill 3" in await last_to(t, "suresh")
    run(work())


@pytest.mark.parametrize("tool, number, asked, kind", [
    ("report", STAFF, {"machine": "treadmill 1", "problem": "belt is torn"}, "complaints.report"),
    ("visit_day", VENDOR, {"day": "tomorrow", "at": "11 am"}, "complaints.visit")])
def test_the_agent_cannot_say_yes_for_them(voice, run, monkeypatch, tool, number, asked, kind):
    """A yes in the same breath as the question: nobody has heard it yet, so it is only asked again."""
    async def work():
        async with browser() as b:
            t = await begin(b)
            token = (await ring(b, t, number))["pass"]

            async def tell(**said):
                return (await b.post(f"/voice/{tool}", json={"pass": token} | asked | said, headers=KEY)).json()

            monkeypatch.setattr(voice_side, "SOONEST", 5)
            first = got = await tell()
            assert first["say"].endswith("?") and first["draft"]
            for _ in range(2):                                              # each time the wait starts anew
                got = await tell(draft=got["draft"], yes="yes")
                assert got["done"] is False and got["say"] == first["say"] and got["draft"]
            assert await told(t) == [] and await logged(t, kind) == 0
            now = voice_side.time.time()
            monkeypatch.setattr(voice_side.time, "time", lambda: now + 6)
            assert (await tell(draft=got["draft"], yes="yes"))["done"] is True and await logged(t, kind) == 1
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


def test_the_greeting_is_by_name_short_and_about_their_work():
    def who(role, language):
        return Caller(1, 1, "Asha", role, "", language)

    two = ["Pump 2: leaking", "Fan: noisy"]
    assert voice_side.greeting(who("staff", "en"), []) == "Hello Asha, Saathi here. What do you need?"
    assert voice_side.greeting(who("staff", "en"), ["Pump 2: leaking, told"]) == "Hello Asha, Saathi here. Is it about Pump 2?"
    assert voice_side.greeting(who("manager", "en"), two) == "Hello Asha, Saathi here. 2 repairs are open. What do you need?"
    assert voice_side.greeting(who("vendor", "en"), two) == "Hello Asha, Saathi here. 2 repairs are waiting. Which day can you come for Pump 2?"
    assert voice_side.greeting(who("staff", "ur"), []).startswith("Hello Asha")      # the agent does not speak it: English
    for language in calls.SPEAKS:
        for role in ("staff", "vendor"):
            for jobs in ([], two[:1], two):
                first = voice_side.greeting(who(role, language), jobs)
                assert "Asha" in first and "{" not in first and len(first.split()) <= 16
                assert jobs == [] or first.endswith("?")
                assert language == "en" or tongues.LETTERS[language][0] and re.search(f"[{tongues.LETTERS[language][1]}]", first)


async def told(tenant):
    """What is on its way to the others because of a call."""
    async with db.tx(tenant) as c:
        return [r["t"] for r in await db.rows(c, "select body ->> 'text' as t from outbound where source like 'voice:%%' and source not like 'voice:danger%%' and state <> 'failed' order by id")]


def test_yes_and_then_but_the_other_one(voice, run):
    """Cut at the pause: "yes" alone was acted on, and FitWorld was told about bike 2 before "but bike 1" was heard."""
    async def work():
        async with browser() as b:
            t = await begin(b)
            token = (await ring(b, t, STAFF))["pass"]

            async def tell(**said):
                return (await b.post("/voice/report", json={"pass": token} | said, headers=KEY)).json()

            async def faults():
                async with db.tx(t) as c:
                    return [(r["name"], r["status"]) for r in await db.rows(c, "select a.name, x.status from complaint x join asset a on a.id = x.asset where a.tag like 'CB%%' order by x.id")]

            async def book(machine, problem):
                asked = await tell(machine=machine, problem=problem)
                return await tell(draft=asked["draft"], yes="yes")

            saved = await book("exercise bike 2", "pedal is loose")
            assert saved["done"] is True and saved["say"].startswith("Done. Exercise bike 2: ")
            await work_off()                                                    # nobody is told yet
            async with db.tx(t) as c:
                assert {r["state"] for r in await db.rows(c, "select state from outbound where source like 'voice:%%'")} == {"queued"}
            other = await tell(machine="exercise bike 1")
            assert other["done"] is False and other["say"].startswith("I have dropped Exercise bike 2. Exercise bike 1: pedal is loose.") and other["draft"]
            assert await told(t) == [] and await faults() == [("Exercise bike 2", "cancelled")]
            assert (await tell(machine="exercise bike 1", draft=other["draft"], yes="yes"))["done"] is True
            assert await faults() == [("Exercise bike 2", "cancelled"), ("Exercise bike 1", "told")]
            assert (sent := await told(t)) and all("bike 2" not in x for x in sent)

            again = await tell(machine="exercise bike 2", problem="seat is torn")      # another fault is a second report: both stay
            assert "dropped" not in again["say"] and (await tell(machine="exercise bike 2", draft=again["draft"], yes="yes"))["done"] is True
            assert (await faults())[1:] == [("Exercise bike 1", "told"), ("Exercise bike 2", "told")]
    run(work())


def test_an_unknown_machine_is_never_taken_as_saved(voice, run):
    """Misheard as "grind mill 3": we only asked "Which one is it?", and the caller was told that it was reported."""
    async def work():
        async with browser() as b:
            t = await begin(b)
            token = (await ring(b, t, STAFF))["pass"]

            async def tell(**said):
                return (await b.post("/voice/report", json={"pass": token} | said, headers=KEY)).json()

            for more in ({"problem": "not starting"}, {"yes": "yes"}):
                got = await tell(machine="grind mill 3", **more)
                assert got["done"] is False and got["draft"] == "" and got["say"].startswith("Nothing is saved yet. I do not find grind mill 3. ")
                assert got["say"].endswith("?")
            assert (await tell(machine="treadmill", yes="yes"))["say"].startswith("Nothing is saved yet. Which")      # known, but not which
            assert (await tell(machine="treadmill", problem="belt is torn"))["say"].startswith("Which")               # a plain first question stays short
            assert await told(t) == []
    run(work())


def test_a_name_in_other_letters(voice, run, monkeypatch):
    """"ट्रेडमिल 1" was heard rightly, and then "not in the records"."""
    asked = []

    async def english(text, language):
        asked.append((text, language))
        if "ಬೈಕ್" in text:
            raise TimeoutError
        return {"ट्रेडमिल 1": "Treadmill 1.", "ट्रेडमिल 3": "Treadmill 3"}[text]

    monkeypatch.setattr(names, "into_english", english)

    async def work():
        async with browser() as b:
            t = await begin(b)
            token = (await ring(b, t, STAFF))["pass"]
            firm = (await ring(b, t, VENDOR))["pass"]

            async def ask(tool, who=token, **said):
                return (await b.post(f"/voice/{tool}", json={"pass": who} | said, headers=KEY)).json()

            assert (await ask("things", machine="ट्रेडमिल 1"))["say"].startswith("Treadmill 1, ")
            assert (await ask("things", machine="ಬೈಕ್ 1"))["say"] == "I do not find that one in the records."      # the translator failed: said as before
            first = await ask("report", machine="ट्रेडमिल एक", problem="belt is torn")
            assert first["say"].startswith("Treadmill 1: belt is torn.") and first["draft"]
            assert (await ask("report", machine="ट्रेडमिल एक", draft=first["draft"], yes="हाँ"))["done"] is True
            due = await ask("visit_day", firm, machine="ट्रेडमिल तीन", day="tomorrow")
            assert (await ask("visit_day", firm, yes="हाँ", draft=due["draft"]))["done"] is True
            assert ("ट्रेडमिल 3", "hi") in asked and ("ಬೈಕ್ 1", "kn") in asked and "Treadmill" not in str(asked)
            before = len(asked)
            await ask("things", machine="treadmill 1")
            assert len(asked) == before                                        # English letters need no translator
    run(work())


def test_only_the_correction_was_heard(voice, run):
    """The "yes" was lost and "but bike 1" came alone: they had to say again what is wrong."""
    async def work():
        async with browser() as b:
            t = await begin(b)
            token = (await ring(b, t, STAFF))["pass"]

            async def tell(**said):
                return (await b.post("/voice/report", json={"pass": token} | said, headers=KEY)).json()

            asked = await tell(machine="exercise bike 2", problem="pedal is loose")
            assert (await tell(machine="treadmill 1"))["say"] == "What is wrong with Treadmill 1?"       # nothing was asked before: nothing to carry over
            assert (await tell(machine="treadmill 1", draft=token))["say"] == "What is wrong with Treadmill 1?"
            other = await tell(machine="exercise bike 1", draft=asked["draft"])
            assert other["done"] is False and other["say"].startswith("Exercise bike 1: pedal is loose.") and other["draft"] and await told(t) == []
            assert (await tell(machine="exercise bike 1", draft=other["draft"], yes="yes"))["say"].startswith("Done. Exercise bike 1: ")
    run(work())


def test_the_question_is_short_on_a_call(voice, run):
    """It took 14 seconds to say, and a "yes" said meanwhile was not heard. The chat still shows all of it."""
    async def work():
        async with browser() as b:
            t = await begin(b)
            token = (await ring(b, t, STAFF))["pass"]
            tell = lambda **said: b.post("/voice/report", json={"pass": token} | said, headers=KEY)  # noqa: E731
            asked = (await tell(machine="exercise bike 1", problem="pedal is loose")).json()
            assert asked["say"] == "Exercise bike 1: pedal is loose. It is at cardio corner. It is under FitWorld's warranty, except the pedals. Shall I tell FitWorld?"
            assert (await tell(draft=asked["draft"], yes="yes")).json()["done"] is True
            ended = (await tell(machine="treadmill 1", problem="belt is torn")).json()["say"]
            assert re.search(r"ended on \d+ \w+ \d{4}\.", ended)                 # a day that has passed is still said
    run(work())


def test_too_late_to_take_back(voice, run):
    """Once one of the messages has gone, the report stands and the other machine is a new one."""
    async def work():
        async with browser() as b:
            t = await begin(b)
            token = (await ring(b, t, STAFF))["pass"]
            tell = lambda **said: b.post("/voice/report", json={"pass": token} | said, headers=KEY)  # noqa: E731
            asked = (await tell(machine="exercise bike 2", problem="pedal is loose")).json()
            await tell(draft=asked["draft"], yes="yes")
            await make(t, "update outbound set state = 'accepted' where id = (select min(id) from outbound where source like %s)", "voice:%")
            other = (await tell(machine="exercise bike 1", problem="pedal is loose")).json()
            assert "dropped" not in other["say"] and other["say"].startswith("Exercise bike 1: ") and any("bike 2" in x for x in await told(t))
    run(work())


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
            assert got["done"] is False and f" December{hour}. Is that right?" in got["say"]
    run(work())
