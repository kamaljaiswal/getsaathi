"""A few words into English. Sarvam is a stand-in here."""
import json

import httpx
import pytest

from agentkit.sarvam.translate import into_english


def test_what_is_asked_and_a_failure(run, monkeypatch):
    monkeypatch.setenv("SARVAM_API_KEY", "a stand-in")
    asked = []

    def handle(r):
        asked.append(json.loads(r.content))
        return httpx.Response(200, json={"translated_text": " Fan 2 "})

    async def work():
        assert await into_english("पंखा 2", "hi", httpx.MockTransport(handle)) == "Fan 2"
        with pytest.raises(httpx.HTTPStatusError):
            await into_english("पंखा 2", "hi", httpx.MockTransport(lambda r: httpx.Response(429)))
    run(work())
    assert (asked[0]["source_language_code"], asked[0]["target_language_code"]) == ("hi-IN", "en-IN")
