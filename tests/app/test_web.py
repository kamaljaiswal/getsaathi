"""The web page's addresses. Visitors must never see each other's copy, nor reach a real phone."""
import httpx
import pytest

from agentkit.channels.web import Web
from agentkit.sarvam.scripted import ScriptedChat, ScriptedRouter
from agentkit.storage import db, inbox, outbox
from saathi.app import web, wiring
from saathi.app.main import app
from saathi.modules import complaints

CHAT = [(r"treadmill 3 is not", ("complaints_report", {"machine": "treadmill 3", "problem": "not starting"}))]


@pytest.fixture
def site(gym, monkeypatch):
    monkeypatch.setenv("SARVAM_API_KEY", "a stand-in")
    web._started.clear()
    return gym


def visitor(at: str = "10.0.0.1") -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.ASGITransport(app, client=(at, 1)), base_url="http://localhost")


async def ready() -> None:
    app.state.talk = await wiring.build(lambda: ScriptedChat(rules=CHAT), ScriptedRouter([(r"not", "service")]))


async def work_off() -> None:
    while await inbox.run_one(app.state.talk.handle) or await outbox.send_one({"web": Web()}, complaints.not_told):
        pass


async def say(v, who, text, tap=False):
    r = await v.post("/demo/send", json={"who": who, "text": text, "tap": tap})
    await work_off()
    return r


async def heard(v, who):
    return [m["text"] for m in (await v.get("/demo/state")).json()["talk"] if m["who"] == who and not m["mine"]]


def test_the_story_on_the_page(site, run):
    async def work():
        await ready()
        async with visitor() as v:
            assert (await v.get("/demo/state")).json() == {"started": False}
            assert (await v.post("/demo/start", json={"place": "gym"})).status_code == 200
            assert (await say(v, "ravi", "treadmill 3 is not starting")).json() == {"left": 39}
            now = (await v.get("/demo/state")).json()
            [mine, answer] = now["talk"]
            assert mine["did"]["agents"] == ["service"] and mine["did"]["tools"] == ["complaints_report"] and not mine["waiting"]
            yes = answer["buttons"][0]
            await say(v, "ravi", yes["id"], tap=True)
            assert "needs a repair" in (await heard(v, "fitworld"))[0]
            now = (await v.get("/demo/state")).json()
            assert [m["text"] for m in now["talk"] if m["mine"]][-1] == "Yes"
            assert now["board"]["broken"] == 1 and now["board"]["ending"] == 1
            assert next(t for t in now["board"]["things"] if t["tag"] == "T3")["stands"].startswith("FitWorld was told")
            assert [(r["status"], r["by"], r["vendor"]) for r in now["board"]["repairs"]] == [("told", "Ravi", "FitWorld")]
            assert (await v.get("/demo/state", params={"seen": now["mark"]})).json() == {"started": True, "same": True}
    run(work())


def test_visitors_are_apart(site, run):
    async def work():
        await ready()
        async with visitor() as a, visitor("10.0.0.2") as b, visitor("10.0.0.3") as nobody:
            for v in (a, b):
                await v.post("/demo/start", json={"place": "gym"})
            await say(a, "ravi", "treadmill 3 is not starting")
            assert (await b.get("/demo/state")).json()["talk"] == []
            assert (await say(nobody, "ravi", "hello")).status_code == 401
            nobody.cookies.set("visitor", "guess")
            assert (await say(nobody, "ravi", "hello")).status_code == 401
            for who in ("stranger", "ravi%", "", "console:ravi"):
                assert (await say(a, who, "hello")).status_code == 404
            async with db.tx() as c:
                to = await db.rows(c, "select distinct split_part(recipient, ':', 1) as channel from outbound")
            assert [r["channel"] for r in to] == ["web"]
    run(work())


def test_limits(site, run, monkeypatch):
    async def work():
        await ready()
        async with visitor() as v:
            assert (await v.post("/demo/start", json={"place": "../gym"})).status_code == 404
            for _ in range(web.STARTS):
                assert (await v.post("/demo/start", json={"place": "office"})).status_code == 200
            assert (await v.post("/demo/start", json={"place": "office"})).status_code == 429
            assert (await say(v, "farhan", "x" * 501)).status_code == 422
            assert (await say(v, "farhan", "   ")).status_code == 422
            monkeypatch.setattr(web, "MESSAGES", 2)
            assert [(await say(v, "farhan", "hello")).status_code for _ in range(3)] == [200, 200, 429]
            monkeypatch.setattr(web, "MESSAGES", 40)
            monkeypatch.setattr(web, "A_DAY", 2)
            assert "tomorrow" in (await say(v, "farhan", "hello")).json()["detail"]
    run(work())


def test_an_old_copy_is_deleted(site, run):
    async def work():
        await ready()
        async with visitor() as v, visitor() as other:
            await v.post("/demo/start", json={"place": "gym"})
            await other.post("/demo/start", json={"place": "gym"})
            await say(v, "ravi", "treadmill 3 is not starting")
            await say(other, "ravi", "treadmill 3 is not starting")
            await web.clean(app.state.talk.memory)
            assert (await v.get("/demo/state")).json()["started"]
            async with db.tx() as c:
                first = (await db.one(c, "select min(id) as id from tenants() where visitor is not null"))["id"]
            _expire(first)
            assert (await v.get("/demo/state")).json() == {"started": False}
            await web.clean(app.state.talk.memory)
            async with db.tx() as c:
                assert first not in [r["id"] for r in await db.rows(c, "select id from tenants()")]
                assert (await db.one(c, "select count(*) as n from inbound"))["n"] == 1
            assert (await other.get("/demo/state")).json()["started"]
    run(work())


def _expire(tenant):
    import psycopg

    from saathi.app.settings import settings
    with psycopg.connect(settings().owner_url) as c:
        c.execute("update tenant set expires_at = now() - interval '1 minute' where id = %s", (tenant,))


def test_the_page_is_locked_down(site, run):
    async def work():
        async with visitor() as v:
            page = await v.get("/simulation")
            assert page.status_code == 200 and "script-src 'self'" in page.headers["content-security-policy"]
            assert (await v.get("/page/journey.js")).status_code == (await v.get("/page/app.js")).status_code == (await v.get("/page/app.css")).status_code == 200
            assert (await v.get("/page/index.html")).status_code == (await v.get("/page/..%2fmain.py")).status_code == 404
            assert [p["id"] for p in (await v.get("/demo/places")).json()] == ["gym", "office"]
            cookie = (await v.post("/demo/start", json={"place": "gym"})).headers["set-cookie"].lower()
            assert "httponly" in cookie and "samesite=strict" in cookie and "secure" not in cookie
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://example.org") as v:
            assert "secure" in (await v.post("/demo/start", json={"place": "gym"})).headers["set-cookie"].lower()
    run(work())


def test_the_simulation_has_its_own_address(site, run):
    async def work():
        async with visitor() as v:
            front = await v.get("/")
            assert front.status_code == 307 and front.headers["location"] == "/simulation"
            page = await v.get("/simulation")
            assert page.status_code == 200 and "Simulation" in page.text and "default-src 'none'" in page.headers["content-security-policy"]
    run(work())
