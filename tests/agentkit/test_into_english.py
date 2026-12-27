"""A few words into English. Sarvam is a stand-in here."""
import asyncio
import json

import httpx
import pytest

from agentkit.sarvam.translate import into_english


def test_what_is_asked_and_a_failure(monkeypatch):
    monkeypatch.setenv("SARVAM_API_KEY", "a stand-in")
    asked = []

    def handle(r):
        asked.append(json.loads(r.content))
        return httpx.Response(200, json={"translated_text": " Fan 2 "})

    async def work():
        assert await into_english("पंखा 2", "hi", httpx.MockTransport(handle)) == "Fan 2"
        await into_english("پنکھا 2", "ur", httpx.MockTransport(handle))
        with pytest.raises(httpx.HTTPStatusError):
            await into_english("पंखा 2", "hi", httpx.MockTransport(lambda r: httpx.Response(429)))
    asyncio.run(work())
    assert (asked[0]["source_language_code"], asked[0]["target_language_code"]) == ("hi-IN", "en-IN")
    assert [a["model"] for a in asked] == ["mayura:v1", "sarvam-translate:v1"]      # Mayura has no Urdu
