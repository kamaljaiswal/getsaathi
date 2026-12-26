"""The call button. Sarvam is a stand-in here: no call is made."""
import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from agentkit import passes
from agentkit.storage import db
from saathi.app import calls, voice as voice_side
from saathi.app.main import app
from saathi.modules import people

from tests_panel import begin, browser, site  # noqa: F401

KEY = {"Authorization": "Bearer a stand-in key"}


@pytest.fixture
def ready(site, monkeypatch):  # noqa: F811
    for name in ("VOICE_TOOL_KEY", "SAMVAAD_API_KEY", "SAMVAAD_ORG_ID", "SAMVAAD_WORKSPACE_ID", "SAMVAAD_APP_ID"):
        monkeypatch.setenv(name, "a stand-in key")


def test_the_pass_says_who_pressed_it(ready, run):
    async def work():
        async with browser() as b:
            t = await begin(b)
            visitor = (await b.get("/demo/state")).json()
            assert visitor["started"]
            async with db.tx(t) as c:
                ravi = next(p for p in await people.everyone(c) if p.name == "Ravi")
            token = passes.make(voice_side.pass_key(), 60, t=t, i=ravi.id, r="staff")
            got = (await b.post("/voice/caller", json={"number": f"web:{token}"}, headers=KEY)).json()
            assert got["role"] == "staff" and got["pass"] and got["name"]
            assert (await b.post("/voice/caller", json={"number": "web:made.up"}, headers=KEY)).json()["role"] == "unknown"
    run(work())


def test_only_our_own_page_and_a_copy_can_call(ready):
    with TestClient(app) as client:
        with pytest.raises(WebSocketDisconnect):
            with client.websocket_connect("/demo/call?who=ravi", headers={"origin": "https://example.org"}) as ws:
                ws.receive_json()
        with client.websocket_connect("/demo/call?who=ravi", headers={"origin": "http://testserver"}) as ws:
            assert ws.receive_json() == {"sorry": "Please start a place first."}


def test_no_button_without_every_setting(site, run, monkeypatch):  # noqa: F811
    monkeypatch.delenv("SAMVAAD_APP_ID", raising=False)

    async def work():
        async with browser() as b:
            assert (await b.get("/demo/voice")).json() == {"on": False}
    run(work())


def test_only_two_calls_at_once(ready, monkeypatch):
    async def somebody(ws, name):
        return {"t": 1, "i": 1, "r": "staff"}

    monkeypatch.setattr(calls, "_who", somebody)
    monkeypatch.setattr(calls, "_now", calls.AT_ONCE)
    with TestClient(app) as client:
        with client.websocket_connect("/demo/call?who=ravi", headers={"origin": "http://testserver"}) as ws:
            assert "on a call just now" in ws.receive_json()["sorry"]


def test_a_call_starts_in_their_language(ready, monkeypatch):
    """Ravi writes Kannada, and every call began in Hindi."""
    began, who = [], {"t": 1, "i": 1, "r": "staff", "language": "kn"}

    async def somebody(ws, name):
        return who

    class Agent:
        def __init__(self, api_key, config, **_):
            began.append(config)

        async def start(self):
            raise ConnectionError

    monkeypatch.setattr(calls, "_who", somebody)
    monkeypatch.setattr("sarvam_conv_ai_sdk.AsyncSamvaadAgent", Agent)
    with TestClient(app) as client:
        for who["language"] in ("kn", "bn", "ur"):          # the agent does not speak the last: it starts as it is set up
            with client.websocket_connect("/demo/call?who=ravi", headers={"origin": "http://testserver"}) as ws:
                assert "could not connect" in ws.receive_json()["sorry"]
    assert [c.initial_language_name and c.initial_language_name.value for c in began] == ["Kannada", "Bengali", None]
    assert all(c.agent_variables["greeting"] for c in began)      # the opening goes with the call: no lookup can lose it
    assert "language" not in (passes.read(voice_side.pass_key(), began[0].user_identifier[4:]) or {"language": 1})
