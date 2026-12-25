"""The panel's first page and its buttons. The same drafts as in the chat, and nothing happens before a yes."""
from datetime import timedelta

from agentkit import drafts, signin as kit
from agentkit.storage import db
from saathi.app import front
from saathi.modules import people
from saathi.modules.people import rules

from tests_panel import begin, browser, last_to, make, site, work_off  # noqa: F401


def test_home_shows_what_needs_a_manager(site, run):
    async def work():
        async with browser() as b:
            t = await begin(b)
            assert (await b.get("/api/me")).json() == {"name": "Suresh", "rank": "owner", "place": "Pragati Gym", "brand": {"logo": "pragati-logo.svg", "colour": "#c2410c", "dark": "#1c1917"}, "simulation": True}
            await make(t, "update complaint set told_at = timestamptz '2026-12-28 09:00+05:30'")       # the tests' own day
            home = (await b.get("/api/home")).json()
            assert home["needs"] == [] and home["question"] is None and home["day"] == "Monday, 28 December 2026"
            assert any("ends" in x["title"] for x in home["coming"])
            for sql, kind, remind in [
                    ("update complaint set told_at = timestamptz '2026-12-25 12:00+05:30'", "No reply", "Remind FitWorld"),
                    ("update complaint set status = 'visit', visit_day = date '2026-12-27'", "Day passed", "Remind FitWorld"),
                    ("update complaint set status = 'refused'", "Refused", "Remind FitWorld"),
                    ("update complaint set status = 'fixed'", "Ready to close", None),
                    ("update complaint set status = 'open', told_at = null", "Not sent", "Tell FitWorld"),
                    ("update vendor set messages_ok_at = null where name = 'FitWorld'", "Not sent", None),
                    ("update complaint set vendor = null", "No vendor", None)]:
                await make(t, sql)
                [need] = (await b.get("/api/home")).json()["needs"]
                assert (need["kind"], need["remind"]) == (kind, remind)
            await make(t, "update complaint set status = 'closed', closed_at = now()")
            assert (await b.get("/api/home")).json()["needs"] == []
    run(work())


def test_a_reminder_is_read_first_and_sent_once(site, run):
    async def work():
        async with browser() as b:
            t = await begin(b)
            await make(t, "update complaint set told_at = told_at - %s", timedelta(days=3))
            async with db.tx(t) as c:
                x = (await db.one(c, "select id from complaint"))["id"]
            q = (await b.post("/api/questions", json={"do": "remind", "complaint": x})).json()["question"]
            assert "FitWorld will get this message" in q["text"] and "still needs a repair: not starting" in q["text"]
            await work_off()
            assert "still needs" not in await last_to(t, "fitworld")
            assert (await b.post("/api/questions", json={"do": "close", "complaint": x})).status_code == 409      # one at a time
            assert (await b.get("/api/home")).json()["question"] == q
            old = await b.post(f"/api/questions/{q['id']}", json={"version": q["version"] - 1, "say": "yes"})
            assert old.json()["question"] == q                                  # the button of another question
            done = (await b.post(f"/api/questions/{q['id']}", json={"version": q["version"], "say": "yes"})).json()
            assert done == {"question": None, "told": ["Done. I have written to FitWorld."]}
            again = (await b.post(f"/api/questions/{q['id']}", json={"version": q["version"], "say": "yes"})).json()
            assert again["told"] == ["That question is already closed."]
            await work_off()
            assert "still needs a repair" in await last_to(t, "fitworld")
            async with db.tx(t) as c:
                n = await db.one(c, "select count(*) as n from outbound where tenant = %s and body ->> 'text' like 'Hello%%still%%'", t)
            assert n["n"] == 1
    run(work())


def test_closing_asks_for_the_cost(site, run):
    async def work():
        async with browser() as b:
            t = await begin(b)
            async with db.tx(t) as c:
                x = (await db.one(c, "select id from complaint"))["id"]
            q = (await b.post("/api/questions", json={"do": "close", "complaint": x})).json()["question"]
            assert "did FitWorld charge anything" in q["text"] and q["words"] and q["buttons"]
            say = lambda q, **a: b.post(f"/api/questions/{q['id']}", json={"version": q["version"], **a})  # noqa: E731
            r = (await say(q, say="words", text="purple")).json()
            assert r["question"] == q and "could not read" in r["told"][0]
            assert (await say(q, say="words", text=" ")).status_code == 422
            r = (await say(q, say="words", text="450 rupees")).json()
            assert r["question"] is None and "Closed: Treadmill 3" in r["told"][0] and "450" in r["told"][0]
            await work_off()
            assert "repaired and closed" in await last_to(t, "ravi")
            assert (await b.get("/api/home")).json()["changed"][0]["text"] == "Treadmill 3 was closed"
    run(work())


def test_a_no_does_nothing(site, run):
    async def work():
        async with browser() as b:
            t = await begin(b)
            async with db.tx(t) as c:
                x = (await db.one(c, "select id from complaint"))["id"]
            for how in ({"say": "no"}, {"say": "words", "text": "leave it"}, {"say": "words", "text": "no"}):
                q = (await b.post("/api/questions", json={"do": "remind", "complaint": x})).json()["question"]
                r = (await b.post(f"/api/questions/{q['id']}", json={"version": q["version"], **how})).json()
                assert r["question"] is None or how.get("text") == "leave it"
                async with db.tx(t) as c:
                    await c.execute("update draft set state = 'dropped' where state = 'open'")
            await work_off()
            assert "still needs" not in await last_to(t, "fitworld")
    run(work())


def test_staff_and_strangers(site, run):
    async def work():
        async with browser() as b, browser("10.0.0.8") as other:
            t = await begin(b)
            mine = await begin(other)
            async with db.tx(t) as c:
                ravi = next(p for p in await people.everyone(c) if p.name == "Ravi")
                x = (await db.one(c, "select id from complaint"))["id"]
            assert mine != t and (await other.post("/api/questions", json={"do": "close", "complaint": x})).status_code == 404
            b.cookies.set("saathi", await kit.open_session(t, ravi.id))
            assert (await b.get("/api/me")).json()["rank"] == "staff"
            home = (await b.get("/api/home")).json()
            assert set(home) == {"day", "hour", "question", "sent"} and home["sent"][0]["title"] == "Treadmill 3: not starting"
            assert (await b.post("/api/questions", json={"do": "close", "complaint": x})).status_code == 403
        async with browser() as nobody:
            for path in ("/api/me", "/api/home"):
                assert (await nobody.get(path)).status_code == 401
            for path, body in (("/api/questions", {"do": "close", "complaint": 1}), ("/api/questions/1", {"version": 0, "say": "yes"})):
                assert (await nobody.post(path, json=body)).status_code == 401
            assert (await nobody.post("/demo/panel")).status_code == 401
    run(work())


def test_a_danger_in_the_panel_warns_too(site, run):
    async def work():
        async with browser() as b:
            t = await begin(b)
            async with db.tx(t) as c:
                [suresh] = await people.managers(c)
                await drafts.start(c, suresh, "complaints.report", {"words": "treadmill 1", "problem": "", "part": "", "said": ""})
            q = (await b.get("/api/home")).json()["question"]
            assert "What is wrong" in q["text"] and not q["buttons"]
            await b.post(f"/api/questions/{q['id']}", json={"version": q["version"], "say": "words", "text": "smoke is coming out"})
            async with db.tx(t) as c:
                assert await db.one(c, "select 1 as yes from outbound where urgent and tenant = %s", t)
    run(work())


def test_the_panels_files(run, tmp_path, monkeypatch):
    (tmp_path / "_next" / "static").mkdir(parents=True)
    (tmp_path / "index.html").write_text("<script src=\"/admin/a.js\"></script><script>go()</script>")
    (tmp_path / "_next" / "static" / "a.js").write_text("1")
    monkeypatch.setattr(front, "BUILT", tmp_path)
    front.files.cache_clear()

    async def work():
        async with browser() as b:
            page = await b.get("/admin/")
            rule = page.headers["content-security-policy"]
            assert page.status_code == 200 and rule.count("'sha256-") == 1 and "unsafe" not in rule
            assert (await b.head("/admin/")).status_code == 200                 # its links look ahead
            assert "immutable" in (await b.get("/admin/_next/static/a.js")).headers["cache-control"]
            for path in ("/admin/nothing", "/admin/../pyproject.toml", "/admin/%2e%2e/%2e%2e/.env"):
                assert (await b.get(path)).status_code == 404
    run(work())
    front.files.cache_clear()


def test_who_may_change_whom():
    who = lambda id, role, owner=False: rules.Member(id, "x", role, owner, True, None)  # noqa: E731
    owner, admin, staff, second = who(1, "manager", True), who(2, "manager"), who(3, "staff"), who(4, "manager", True)
    assert [m.rank for m in (owner, admin, staff)] == ["owner", "admin", "staff"]
    assert rules.may_add(admin, "staff") and not rules.may_add(admin, "admin") and not rules.may_add(owner, "owner") and not rules.may_add(staff, "staff")
    assert rules.may_remove(owner, admin) and not rules.may_remove(admin, owner) and not rules.may_remove(owner, second) and not rules.may_remove(admin, admin)
    assert not rules.may_change_number(admin, owner) and not rules.may_change_number(owner, owner) and rules.may_change_number(owner, second)
    assert rules.may_change_rank(owner, staff, "admin") and not rules.may_change_rank(admin, staff, "admin")
    assert rules.may_ask_to_own(owner, admin, 1) and not rules.may_ask_to_own(owner, admin, 2) and not rules.may_ask_to_own(admin, admin, 1)


def test_the_people_page_is_for_admins_and_shows_no_whole_number(site, run):
    async def work():
        async with browser() as b:
            t = await begin(b)
            got = (await b.get("/api/team")).json()
            assert {"name": "Suresh", "rank": "owner", "reached": "Practice chat"}.items() <= got["people"][0].items()
            assert got["vendors"] and (await b.get("/api/home")).json()["counts"]["assets"] > 0
            await make(t, "update person set address = 'whatsapp:9100000001' where name = 'Ravi'")     # a number nobody can own
            ravi = next(p for p in (await b.get("/api/team")).json()["people"] if p["name"] == "Ravi")
            assert ravi["reached"] == "WhatsApp, ending 0001" and "9100000001" not in (await b.get("/api/team")).text
            async with db.tx(t) as c:
                staff = next(p for p in await people.everyone(c) if p.name == "Ravi")
            await make(t, "update person set address = 'web:made-up:ravi' where name = 'Ravi'")
            b.cookies.set("saathi", await kit.open_session(t, staff.id))
            assert (await b.get("/api/team")).status_code == 403
    run(work())


def test_a_thing_is_found_by_its_serial_and_only_an_admin_by_its_bill(site, run):
    async def work():
        async with browser() as b:
            t = await begin(b)
            line = next(a for a in (await b.get("/api/assets")).json()["assets"] if a["tag"] == "T3")
            assert "SAMPLE-T2001" in line["find"] and "INV-120" in line["find"]
            async with db.tx(t) as c:
                ravi = next(p for p in await people.everyone(c) if p.name == "Ravi")
            b.cookies.set("saathi", await kit.open_session(t, ravi.id))
            line = next(a for a in (await b.get("/api/assets")).json()["assets"] if a["tag"] == "T3")
            assert "SAMPLE-T2001" in line["find"] and "INV-120" not in line["find"]
    run(work())
