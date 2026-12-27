"""A thing's name as a caller said it, in the English letters our records use.

The voice agent mostly writes "fan 1", but sometimes "फैन 1", and then nothing was found."""
import asyncio
import logging

from agentkit.sarvam.translate import into_english
from saathi.app import tongues
from saathi.modules import assets

SOON = 3                         # seconds; somebody is waiting on the line
log = logging.getLogger("saathi")


async def in_english(name: str, typed_in: str | None = None) -> str:
    """As it is, if it is English already or cannot be translated now: then we ask again.
    typed_in: the language of words that are in English letters, such as "kitki hattira"."""
    language = next((code for code, letters in tongues.NATIVE.items() if letters.search(name)), typed_in)
    if not language or language == "en":
        return name
    try:
        async with asyncio.timeout(SOON):
            return (await into_english(assets.digits(name), language)).strip(" .") or name
    except Exception as e:                               # the words are theirs: only the kind is logged
        log.warning("a name was not translated: %s", type(e).__name__)
        return name
