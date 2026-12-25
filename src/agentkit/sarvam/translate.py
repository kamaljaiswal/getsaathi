"""English into an Indian language, in everyday words, with Sarvam Mayura."""
import asyncio
import os
from collections import OrderedDict

import httpx

URL = "https://api.sarvam.ai/translate"
SECONDS = 5
KEEP = 1000
BUSY = (429, 503)
WAITS = (1, 2, None)             # seconds before another try


class Mayura:
    """Remembers what it said: many messages are the same few sentences."""

    def __init__(self, transport=None):
        self.transport, self.seen = transport, OrderedDict()

    async def __call__(self, text: str, language: str, own_letters: bool = True) -> str:
        """own_letters: False writes Hindi or Kannada in English letters. Raises on any failure."""
        key = text, language, own_letters
        if key not in self.seen:
            body = {"input": text, "source_language_code": "en-IN", "target_language_code": f"{language}-IN", "model": "mayura:v1",
                    "mode": "modern-colloquial", "numerals_format": "international"} | ({} if own_letters else {"output_script": "roman"})
            async with httpx.AsyncClient(timeout=SECONDS, transport=self.transport) as http:
                for wait in WAITS:
                    got = await http.post(URL, headers={"api-subscription-key": os.environ["SARVAM_API_KEY"]}, json=body)
                    if got.status_code not in BUSY or wait is None:
                        break
                    await asyncio.sleep(wait)
            got.raise_for_status()
            self.seen[key] = got.json()["translated_text"].strip()
            if len(self.seen) > KEEP:
                self.seen.popitem(last=False)
        return self.seen[key]
