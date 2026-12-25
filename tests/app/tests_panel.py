"""What the tests of the panel share: a visitor's place with one broken thing, and the panel open as its manager."""
import httpx
import pytest

from agentkit import signin as kit
from agentkit.channels.web import Web
from agentkit.sarvam.scripted import ScriptedChat, ScriptedRouter
from agentkit.storage import db, inbox, outbox
from saathi.app import web, wiring
from saathi.app.main import app
from saathi.modules import complaints

H = {"X-Saathi": "1"}
CHAT = [(r"treadmill 3 is not", ("complaints_report", {"machine": "treadmill 3", "problem": "not starting"}))]


@pytest.fixture
def site(gym, monkeypatch):
    monkeypatch.setenv("SARVAM_API_KEY", "a stand-in")
    web._started.clear()
    return gym


def browser(at="10.0.0.9"):
    return httpx.AsyncClient(transport=httpx.ASGITransport(app, client=(at, 1)), base_url="http://localhost", headers=H)


async def begin(b):
    """A visitor with a broken treadmill, FitWorld told, and the panel open as the manager. Gives the tenant."""
    app.state.talk = await wiring.build(lambda: ScriptedChat(rules=CHAT), ScriptedRouter([(r"not", "service")]))
    await b.post("/demo/start", json={"place": "gym"})
    for text in ("treadmill 3 is not starting", "yes"):
        await b.post("/demo/send", json={"who": "ravi", "text": text})
        await work_off()
    assert (await b.post("/demo/panel")).status_code == 200
    return (await kit.whose(b.cookies["saathi"]))[0]


async def work_off():
    while await inbox.run_one(app.state.talk.handle) or await outbox.send_one({"web": Web()}, complaints.not_told):
        pass


async def last_to(tenant, name):
    async with db.tx(tenant) as c:
        row = await db.one(c, "select body ->> 'text' as t from outbound where tenant = %s and recipient like %s order by id desc limit 1", tenant, f"%:{name}")
    return row["t"]


async def make(tenant, sql, *args):
    async with db.tx(tenant) as c:
        await c.execute(sql, args)
