"""Each person hears us in the language and the letters they last wrote in. Records stay in English.

A translation is only sent if every number and every name in it survived, and no weekday or time of day changed. If not, or if the translator fails, the English goes out."""
import asyncio
import logging
import re
from collections import Counter
from dataclasses import replace

from agentkit.identity import Caller
from agentkit.messages import Outbound
from agentkit.storage import db
from saathi.app import tongues
from saathi.app.looks import look
from saathi.modules import assets, complaints, people, vendors

PLAIN = "console:"             # a terminal shows no bold
SPOKEN = tuple(tongues.LETTERS)
ROMAN = {"hi": ("Haan", "Nahi"), "kn": ("Haudu", "Beda")}     # for those who write in English letters
QUOTE = re.compile(r'"[^"]*"|\+\d{8,15}')     # what somebody wrote stays as they wrote it, and no translator reads a phone number
HOLD = "[{}]"
SOON, PATIENT = 3, 9            # seconds. A warning does not wait long for its translation
NUMBER = re.compile(r"\d+")
NAME = re.compile(r"(?<![.!?:\n])(?<!^) ([A-Z][A-Za-z]+)")          # a capital inside a sentence
NO_NAMES = set("""I Shall Which It A Is Monday Tuesday Wednesday Thursday Friday Saturday Sunday January February March April May June July
August September October November December Rs AC ACs AMC""".split())
log = logging.getLogger("saathi")


class Speaker:
    def __init__(self, translate):
        self.translate = translate

    async def __call__(self, tenant: int | None, message: Outbound, urgent: bool) -> Outbound:
        """The same message as this person should read it: their language, and laid out for a small screen."""
        said = await self.words(tenant, message, urgent)
        if message.to.startswith(PLAIN):
            return said
        try:
            return replace(said, text=look(said.text, await _things(tenant, message.to)))
        except Exception as e:                           # how it looks must never stop it
            log.warning("not laid out: %s", type(e).__name__)
            return said

    async def words(self, tenant: int | None, message: Outbound, urgent: bool) -> Outbound:
        who = await person_or_vendor(tenant, message.to)
        if not message.english or not who or who.language not in SPOKEN:
            return message
        quotes = QUOTE.findall(message.text)
        slots = iter(range(len(quotes)))
        text = QUOTE.sub(lambda m: HOLD.format(next(slots)), message.text)
        try:
            async with asyncio.timeout(SOON if urgent else PATIENT):
                for places in (False, True):             # a list of three once lost its last name: then the places stay as written too
                    held = tuple(sorted(names(text) | await _on_record(who.tenant, text, places)))
                    said = await self.translate(text, who.language, who.own_letters, held)
                    if whole := kept(text, said) and not complaints.clash(text, said):
                        break
        except Exception as e:                           # its words may hold the message: only the kind is logged
            log.warning("not translated: %s", type(e).__name__)
            return message
        if not whole:
            log.warning("a translation lost a number or a name, or changed a day")
            return message
        for i, q in enumerate(quotes):
            said = said.replace(HOLD.format(i), q)
        if urgent:                                       # a danger: nobody should depend on a translation alone
            said = f"{said}\n\n{message.text}"
        titles = dict(zip(("yes", "no"), tongues.BUTTONS[who.language] if who.own_letters else ROMAN.get(who.language, ("Yes", "No"))))
        return replace(message, text=said, buttons=tuple(replace(b, title=titles.get(b.id.split(":")[0], b.title)) for b in message.buttons))


async def person_or_vendor(tenant: int | None, address: str) -> Caller | None:
    person = await people.at(address)
    return person or next((v for v in await vendors.at(address) if tenant in (None, v.tenant)), None)


async def _things(tenant: int | None, to: str) -> set[str]:
    """An answer to somebody comes without a place: it is theirs."""
    if tenant is None and (who := await person_or_vendor(None, to)):
        tenant = who.tenant
    if tenant is None:
        return set()
    async with db.tx(tenant) as c:
        return {a.name for a in await assets.everything(c, retired=True) if len(a.name) > 2}


async def _on_record(tenant: int, text: str, places: bool = False) -> set[str]:
    """The things, tags, places, people and vendors that this message names, whole: "Pump 3" is not three o'clock."""
    async with db.tx(tenant) as c:
        things = await assets.everything(c, retired=True)
        known = {a.name for a in things} | {a.place for a in things if places or _is_a_name(a.place)} | {p.name for p in await people.everyone(c)} | {v.name for v in await vendors.everyone(c)}
    tags = {a.tag for a in things if re.search("[A-Za-z]", a.tag) and re.search(rf"\b{re.escape(a.tag)}\b", text)}      # as on its label
    return tags | {n for n in known if n and len(n) > 2 and n in text}


def _is_a_name(place: str | None) -> bool:
    """"Block C" and "room 2" stay as they are. "Near the door" in small letters is plain words, and is translated."""
    return bool(place) and (not place[0].islower() or bool(NUMBER.search(place)))


def names(text: str) -> set[str]:
    return {n for n in NAME.findall(text) if n not in NO_NAMES}


def kept(text: str, said: str) -> bool:
    """Did each number and each name come through?"""
    return bool(said) and Counter(NUMBER.findall(text)) == Counter(NUMBER.findall(said)) and all(n.lower() in said.lower() for n in names(text))
