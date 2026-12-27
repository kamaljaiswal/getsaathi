"""A list keeps its lines when it is translated."""
import asyncio
import json

import httpx

from agentkit.sarvam.translate import Translator


def test_line_by_line(monkeypatch):
    monkeypatch.setenv("SARVAM_API_KEY", "x")
    asked = []

    def answer(request):
        asked.append(json.loads(request.content)["input"])
        return httpx.Response(200, json={"translated_text": "<" + asked[-1].replace("\n", " ") + ">"})

    say = Translator(httpx.MockTransport(answer))
    got = asyncio.run(say("To arrange:\n- one\n- two\nDone.", "hi", own_letters=False))
    assert got == "<To arrange:>\n- <one>\n- <two>\n<Done.>" and sorted(asked) == ["Done.", "To arrange:", "one", "two"]
