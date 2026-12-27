"""English into an Indian language: Sarvam Mayura, in everyday words, and Sarvam-Translate for the languages Mayura does not have.

Hindi in its own letters is formal. In English letters, and in most others, it is Mayura's classic style: the modern one
leaves too many English words in ("Kya yah right hai?", "Sunday, 4 pm-এ"). Two stay modern: in classic, Malayalam got a weekday
wrong, and Tamil says "you must come". Days and months that are still English are written by dates.py."""
import asyncio
import os
import re
from collections import OrderedDict

import httpx

from agentkit.sarvam.dates import own

URL = "https://api.sarvam.ai/translate"
SECONDS = 5
KEEP = 1000
BUSY = (429, 503)
WAITS = (1, 2, None)             # seconds before another try
EVERYDAY = frozenset("bn gu hi kn ml mr od pa ta te".split())      # what Mayura has; the others are formal and in their own letters
FORMAL = frozenset({"hi"})       # asked of Mayura, when written in their own letters
CLASSIC = frozenset("hi kn bn mr gu pa od te".split())     # whole sentences in their language


class Translator:
    """Remembers what it said: many messages are the same few sentences."""

    def __init__(self, transport=None):
        self.transport, self.seen = transport, OrderedDict()

    async def __call__(self, text: str, language: str, own_letters: bool = True, names: tuple[str, ...] = ()) -> str:
        """own_letters: False writes Hindi or Kannada in English letters. names: must stay as they are written.
        Raises on any failure."""
        if "\n- " in text:                  # a list: translated whole, its lines run into one
            async def line(one: str) -> str:
                mark, words = ("- ", one[2:]) if one.startswith("- ") else ("", one)
                return mark + await self(words, language, own_letters, names) if words.strip() else one
            return "\n".join(await asyncio.gather(*map(line, text.split("\n"))))
        key = text, language, own_letters, names
        if key not in self.seen:
            body = {"source_language_code": "en-IN", "target_language_code": f"{language}-IN", "numerals_format": "international"}
            formal = language in FORMAL and own_letters
            held = () if language in EVERYDAY and not formal else names      # in everyday words Mayura leaves names alone
            for i, name in sorted(enumerate(held), key=lambda x: -len(x[1])):      # "Pump 3" before "Pump"
                text = re.sub(rf"\b{re.escape(name)}\b", f"{{{i}}}", text)
            if language in EVERYDAY:
                body |= {"model": "mayura:v1", "mode": "formal" if formal else "classic-colloquial" if language in CLASSIC else "modern-colloquial"} | ({} if own_letters else {"output_script": "roman"})
            else:
                body |= {"model": "sarvam-translate:v1"}
            body["input"] = text
            async with httpx.AsyncClient(timeout=SECONDS, transport=self.transport) as http:
                for wait in WAITS:
                    got = await http.post(URL, headers={"api-subscription-key": os.environ["SARVAM_API_KEY"]}, json=body)
                    if got.status_code not in BUSY or wait is None:
                        break
                    await asyncio.sleep(wait)
            got.raise_for_status()
            said = got.json()["translated_text"].strip()
            for i, name in enumerate(held):
                said = said.replace(f"{{{i}}}", name)
            self.seen[key] = said = own(said, language) if own_letters else said
            if len(self.seen) > KEEP:
                self.seen.popitem(last=False)
        return self.seen[key]


async def into_english(text: str, language: str, transport=None) -> str:
    """A few words, such as a name. One try: somebody is waiting. Raises on any failure."""
    body = {"input": text, "source_language_code": f"{language}-IN", "target_language_code": "en-IN", "mode": "formal",
            "model": "mayura:v1" if language in EVERYDAY else "sarvam-translate:v1"}
    async with httpx.AsyncClient(timeout=SECONDS, transport=transport) as http:
        got = await http.post(URL, headers={"api-subscription-key": os.environ["SARVAM_API_KEY"]}, json=body)
    got.raise_for_status()
    return got.json()["translated_text"].strip()
