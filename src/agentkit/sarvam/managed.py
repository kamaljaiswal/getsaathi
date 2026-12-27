"""Gives one task to a Sarvam Managed Agent: files in, one file out. We ask how far it is, so nothing stays connected."""
import hashlib
import json
import os
import uuid

import httpx

URL = "https://chat.sarvamclaw.sarvam.ai"


class Managed:
    def __init__(self, agent: str, transport=None):
        self.agent, self.transport = agent, transport

    def _http(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(base_url=URL, timeout=30, transport=self.transport,
                                 headers={"Authorization": f"Bearer {os.environ['SARVAM_API_KEY']}", "X-Panja-Origin": "managed_agents"})

    def _plain(self) -> httpx.AsyncClient:
        """For their file store: our key must not go there."""
        return httpx.AsyncClient(timeout=60, transport=self.transport)

    async def open(self) -> str:
        """A new session. Keep its number before giving it work: with it the session can be deleted."""
        async with self._http() as http:
            return (await http.post("/v1/conversations", json={"agentId": self.agent})).raise_for_status().json()["id"]

    async def start(self, session: str, say: str, files: dict[str, dict]) -> str:
        """`files`: name and content, sent as JSON. Gives the number of the turn, which goes on without us."""
        async with self._http() as http:
            parts = [{"type": "text", "text": say}, *[await self._file(http, session, name, json.dumps(what, ensure_ascii=False).encode()) for name, what in files.items()]]
            r = await http.post("/v1/responses", json={"id": session, "stream": False, "message": {"id": str(uuid.uuid4()), "role": "user", "parts": parts}})
            return r.raise_for_status().json()["responseId"]

    async def _file(self, http, session: str, name: str, raw: bytes) -> dict:
        about = {"conversationId": session, "filename": name, "mimeType": "application/json", "sizeBytes": len(raw)}
        to = (await http.post("/v1/artifacts/upload-url", json=about)).raise_for_status().json()
        async with self._plain() as store:
            (await store.put(to["uploadUrl"], content=raw, headers={"Content-Type": "application/json"})).raise_for_status()
        kept = {"artifactId": to["artifactId"], "storagePath": to["storagePath"], "sha256Hex": hashlib.sha256(raw).hexdigest()}
        (await http.post("/v1/artifacts/commit", json=about | kept)).raise_for_status()
        return {"type": "file", "mediaType": "application/json", "filename": name, "url": f"artifact://{to['artifactId']}",
                "providerMetadata": {"custom": {"artifactId": to["artifactId"], "filename": name}}}

    async def state(self, session: str, turn: str) -> str:
        """in_progress, completed, or anything else: it did not work."""
        async with self._http() as http:
            return (await http.get(f"/v1/conversations/{session}/responses/{turn}/status")).raise_for_status().json()["status"]

    async def made(self, session: str, name: str, most: int = 5_000_000) -> bytes | None:
        """The newest file of that name that the agent made. None: there is none, or it is too big."""
        async with self._http() as http:
            found = (await http.get(f"/v1/conversations/{session}/artifacts")).raise_for_status().json()["data"]
            own = [f for f in found if f["originalName"].rsplit("/", 1)[-1] == name and f.get("origin") != "user_upload"]
            if not own:
                return None
            last = max(own, key=lambda f: str(f.get("createdAt", "")))
            link = (await http.get(f"/v1/conversations/{session}/artifacts/{last['artifactId']}/download-url")).raise_for_status().json()["url"]
        async with self._plain() as store:
            raw = (await store.get(link)).raise_for_status().content
        return raw if len(raw) <= most else None

    async def forget(self, session: str) -> None:
        """Stop what still runs there, and delete the session and its files. Gone already is as good."""
        async with self._http() as http:
            await http.post(f"/v1/conversations/{session}/stop")     # nothing may be running: any answer will do
            r = await http.delete(f"/v1/conversations/{session}")
        if r.status_code != 404:
            r.raise_for_status()
