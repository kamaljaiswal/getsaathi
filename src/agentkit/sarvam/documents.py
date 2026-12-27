"""Reads the fields of a paper from its photo with Sarvam Document AI. A job: send it, wait, fetch the result."""
import asyncio
import json
import os

import httpx

URL = "https://api.sarvam.ai/doc-ai/v1"
SECONDS = 45
THE_FILE = (400, 413, 415, 422)   # these answers are about the file. Any other is about the service: busy, down, no credit


class Unreadable(Exception):
    """The service could not read it, or took too long. It never carries what the paper says."""


class Busy(Exception):
    """The service did not do its work. Nothing is known to be wrong with the paper."""


class Reader:
    def __init__(self, transport=None):
        self.transport = transport

    async def _call(self, method: str, path: str, **what) -> dict:
        async with httpx.AsyncClient(timeout=20, transport=self.transport) as http:
            got = await http.request(method, URL + path, headers={"api-subscription-key": os.environ["SARVAM_API_KEY"]}, **what)
        got.raise_for_status()
        return got.json()

    async def send(self, photo: bytes, schema: dict) -> str:
        """The job's number. Keep it: asking for its result again costs nothing, sending it again does."""
        what = {"schema": json.dumps(schema), "language": "en-IN", "output_format": "json"}
        try:
            return (await self._call("POST", "/job/extract", files={"file": ("photo.jpg", photo, "image/jpeg")}, data=what))["job_id"]
        except httpx.HTTPStatusError as e:
            code = e.response.status_code
            raise (Unreadable if code in THE_FILE else Busy)(f"status {code}") from None

    async def result(self, job: str) -> dict:
        """Only the fields that the schema asks for."""
        try:
            async with asyncio.timeout(SECONDS):
                while (state := (await self._call("GET", f"/job/{job}/status"))["status"]) != "completed":
                    if state in ("failed", "rejected", "partially_completed"):
                        raise Unreadable(state)
                    await asyncio.sleep(1)
                return (await self._call("GET", f"/job/{job}/results"))["result"]
        except TimeoutError:
            raise Busy("took too long") from None
