"""Taking in what somebody sends: a voice note becomes words, and we note which language they use."""
import logging
from dataclasses import replace

import httpx

from agentkit.identity import Caller
from agentkit.messages import Inbound
from agentkit.sarvam.speech import Unheard
from saathi.app import tongues, words
from saathi.modules import people

SHORT = 2                        # words in a voice note that may not change their language
MOST = 2000                      # letters; a note of 30 seconds is far shorter
log = logging.getLogger("saathi")


async def as_words(ear, channels: dict, m: Inbound) -> Inbound | None:
    """The voice note as if they had typed it, or None if we could not hear it."""
    try:
        sound = await channels[m.sender.split(":", 1)[0]].media(m.media or "")
        return replace(m, kind="text", text=(await ear(sound))[:MOST], heard=True)
    except (Unheard, httpx.HTTPError, KeyError, ValueError) as e:
        log.warning("a voice note was not heard: %s", type(e).__name__)
        return None


async def language(c, me: Caller, text: str, heard: bool = False) -> Caller:
    """We answer in the language and the letters they last wrote or spoke in."""
    if heard and len(words.split(text)) <= SHORT:        # too little sound to tell one language from another
        return me
    spoken, letters = words.language(text, me.language), words.in_own_letters(text)
    if heard and {spoken, me.language} in tongues.ALIKE:
        return me
    if not spoken or (spoken, letters) == (me.language, me.own_letters):
        return me
    await people.remember_language(c, me.id, spoken, letters)
    return replace(me, language=spoken, own_letters=letters)
