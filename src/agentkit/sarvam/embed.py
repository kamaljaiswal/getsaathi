"""What a text means, as numbers, with EmbeddingGemma 2 on Sarvam's Token Factory. Texts that mean alike get numbers that lie close."""
import math
import os

import httpx

URL = "https://api.sarvam.ai/v2/embeddings"
MODEL = "embeddinggemma-2"
AT_ONCE = 32                     # texts in one request
QUESTION, PASSAGE = 3, 15        # seconds: a person is waiting for an answer to a question


class Gemma:
    def __init__(self, transport=None):
        self.transport = transport

    async def question(self, words: str) -> list[float]:
        [found] = await self._ask([f"task: search result | query: {words}"], QUESTION)
        return found

    async def passages(self, title: str, parts: list[str]) -> list[list[float]]:
        texts, out = [f"title: {title} | text: {part}" for part in parts], []
        for start in range(0, len(texts), AT_ONCE):
            out += await self._ask(texts[start:start + AT_ONCE], PASSAGE)
        return out

    async def _ask(self, texts: list[str], seconds: int) -> list[list[float]]:
        """Each of length one, so that two are compared by multiplying. Raises on any failure."""
        async with httpx.AsyncClient(timeout=seconds, transport=self.transport) as http:
            got = await http.post(URL, headers={"api-subscription-key": os.environ["SARVAM_API_KEY"]}, json={"model": MODEL, "input": texts})
        got.raise_for_status()
        found = [d["embedding"] for d in sorted(got.json()["data"], key=lambda d: d.get("index", 0))]
        if len(found) != len(texts):
            raise ValueError("not one for each text")
        return [[x / (math.hypot(*v) or 1.0) for x in v] for v in found]
