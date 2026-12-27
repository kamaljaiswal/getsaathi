"""The client of a managed agent, against a stand-in for Sarvam and one for its file store."""
import asyncio
import json

import httpx
import pytest

from agentkit.sarvam import managed


@pytest.fixture
def sarvam(monkeypatch):
    monkeypatch.setenv("SARVAM_API_KEY", "a stand-in")
    seen, files = [], [{"artifactId": "a0", "originalName": "report.pdf", "origin": "user_upload", "createdAt": "9"},
                       {"artifactId": "a1", "originalName": "out/report.pdf", "origin": "agent", "createdAt": "1"},
                       {"artifactId": "a2", "originalName": "out/report.pdf", "origin": "agent", "createdAt": "2"}]

    def answer(r: httpx.Request):
        seen.append(r)
        path = r.url.path
        if r.url.host == "store.example":
            return httpx.Response(200, content=b"%PDF-" + path.encode())
        assert r.headers["authorization"] == "Bearer a stand-in" and r.headers["x-panja-origin"] == "managed_agents"
        if r.method == "DELETE" or path.endswith("/stop"):
            return httpx.Response(404)
        return httpx.Response(200, json={"/v1/conversations": {"id": "s1"}, "/v1/responses": {"responseId": "t1"}, "/v1/artifacts/commit": {},
                                         "/v1/artifacts/upload-url": {"uploadUrl": "https://store.example/up", "artifactId": "f1", "storagePath": "p"},
                                         "/v1/conversations/s1/responses/t1/status": {"status": "completed"}, "/v1/conversations/s1/artifacts": {"data": files},
                                         "/v1/conversations/s1/artifacts/a2/download-url": {"url": "https://store.example/a2"}}[path])
    return managed.Managed("agent-1", httpx.MockTransport(answer)), seen


def test_files_go_in_and_the_newest_file_of_the_agent_comes_out(sarvam):
    m, seen = sarvam

    async def work():
        assert await m.open() == "s1"
        assert await m.start("s1", "Please", {"figures.json": {"n": 3}}) == "t1"
        assert await m.state("s1", "t1") == "completed"
        assert await m.made("s1", "report.pdf") == b"%PDF-/a2" and await m.made("s1", "other.pdf") is None and await m.made("s1", "report.pdf", 3) is None
        await m.forget("s1")                             # it is gone already: that is fine
    asyncio.run(work())
    store = [r for r in seen if r.url.host == "store.example"]
    assert store and all("authorization" not in r.headers for r in store) and json.loads(store[0].content) == {"n": 3}
    sent = json.loads(next(r for r in seen if r.url.path == "/v1/responses").content)
    assert [p["type"] for p in sent["message"]["parts"]] == ["text", "file"] and sent["message"]["parts"][1]["url"] == "artifact://f1"
