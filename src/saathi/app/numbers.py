"""Phone numbers in the chat. Code takes one out of a message before any model reads it, and keeps it only as a vendor's.
An admin who asks for a vendor's number gets it from code as well: no model and no translator ever sees one."""
import re
import unicodedata
from dataclasses import replace
from datetime import datetime, timezone

from fastapi import HTTPException

from agentkit import drafts
from agentkit.channels import whatsapp
from agentkit.graph import Turn
from agentkit.storage import db
from saathi.app import team, words
from saathi.app.settings import settings
from saathi.modules import people, vendors

LOOKS = re.compile(r"(?<![\w+])\+?\d(?:[\s().-]{0,2}\d){9,14}(?!\w)")
PHONE = re.compile(r"\b(numbers?|phone|mobile|whats\s?app|contact|cell|no)\b|नंबर|नम्बर|फ़?ोन|मोबाइल|ನಂಬರ್|ಫೋನ್|ಮೊಬೈಲ್", re.IGNORECASE)
OTHER = re.compile(r"\b(serial|invoice|bill|model|order|receipt|account|gst\w*|barcode|sr)\b", re.IGNORECASE)      # a number of something else
# What can only be a phone number, also with nothing beside it that says so: an Indian mobile, or any with a + in front.
BARE = re.compile(r"(?<!\w)(?:(?:\+?91[\s-]{0,2}|0)?[6-9](?:[\s.-]?\d){9}|91\d{10}|\+\d(?:[\s().-]{0,2}\d){9,14})(?!\w)")
CLEAR = re.compile(r"\b(phone|mobile|cell|contact|whats\s?app|call)\b", re.IGNORECASE)      # "number" alone may be a serial number
SHORT = 8                        # words beside the number: more, and the message is about something else
HIDDEN = "(a phone number)"
ONLY_ADMIN = "Only an admin can give me a vendor's number."
NOT_FOR_STAFF = "Only an admin can see a vendor's number."
NOUN = r"(?:phone|mobile|cell|contact|whats\s?app|फ़?ोन|मोबाइल|ಫೋನ್|ಮೊಬೈಲ್)"
# "FitWorld's phone", "contact number of FitWorld", but not "phone FitWorld": that asks for a call. {}: the vendor
WANTED = re.compile(rf"\b(?:numbers?|nambar)\b|नंबर|नम्बर|ನಂಬರ್|{NOUN}\s+(?:no|num)\b|{{}}.*{NOUN}|{NOUN}\s+(?:of|for)\b", re.IGNORECASE)
# Any other word, such as "wrong", "change" or "many", and it is about something else.
ASKS = set("""what whats is the s of for a an me i we you can could do does have has get give share show send tell need want please pls their about and
number numbers phone mobile cell contact whatsapp no num details nambar ka ki ke ko kya hai hain do dedo de dijiye batao bataiye bata bhejo chahiye mujhe
enu yenu kodi kodu beku heli helu nanage का की के क्या है दो दीजिए बताओ बताइए चाहिए मुझे नंबर नम्बर फोन फ़ोन मोबाइल
ನಂಬರ್ ಫೋನ್ ಮೊಬೈಲ್ ಏನು ಕೊಡಿ ಬೇಕು ಹೇಳಿ ನನಗೆ""".split())
ONE = "Please send me one number at a time."
PAGE = "The number of one of your people is changed on the People page."
NEW = "Your number is new. For one day nothing about people can be changed from it."


def _full(typed: str) -> str:
    """As it is on the approved list, also if they left out the country code."""
    digits = "".join(ch for ch in typed if ch.isdigit())
    digits = digits[1:] if len(digits) == 11 and digits[0] == "0" else digits
    ends = [n for n in settings().whatsapp_allowed if n.endswith(digits)] if len(digits) == 10 else []
    return ends[0] if len(ends) == 1 else digits


async def taken(turn: Turn) -> str | None:
    """What to say if somebody gave a vendor's number; "" if the question that we ask now says it all. None: the message is about something else."""
    text, me = turn.message.text, turn.me
    found = {_full(n) for n in LOOKS.findall(text)}
    if not found or OTHER.search(text) or not (PHONE.search(text) or found & settings().whatsapp_allowed or await _only_a_vendor(me, text)):
        return None
    rest = LOOKS.sub(HIDDEN, text)
    turn.message, turn.me = replace(turn.message, text=rest), replace(me, said=rest)      # the agents, and what they remember
    async with db.tx(me.tenant) as c:
        firm = vendors.named(rest, await vendors.everyone(c))
        said = words.split(rest)
        if not firm and len(said) > SHORT + 3:
            return None
        if me.role != "manager":
            return ONLY_ADMIN
        if not firm and any({(name := p.name.lower().split()[0]), f"{name}s"} & set(said) for p in await people.everyone(c)):
            return PAGE
        if len(found) > 1:
            return ONE
        if people.rules.resting(await people.member(c, me.id), datetime.now(timezone.utc)):
            return NEW
        try:
            address = await team.approved(c, me.tenant, found.pop())
        except HTTPException as no:
            return no.detail
        if await people.at(address):
            return "That number is already one of your people's."
        await drafts.start(c, turn.me, "vendors.connect", {"address": address} | ({"vendor": firm.id} if firm else {}))
    return ""


def without(text: str) -> str:
    """The words as a model may read them. A serial or an invoice number stays."""
    plain = "".join(str(unicodedata.decimal(ch)) if ch.isdecimal() else ch for ch in text)       # as long as before
    spans = [m.span() for m in BARE.finditer(plain)] + [m.span() for m in LOOKS.finditer(plain) if _full(m[0]) in settings().whatsapp_allowed]
    out, end = [], 0
    for a, b in sorted(spans):
        if a < end or _of_something_else(text, a, b):
            continue
        out += [text[end:a], HIDDEN]
        end = b
    return "".join(out) + text[end:]


def hide(turn: Turn) -> None:
    """From here on nobody reads a phone number in it: no router, no agent, no translator, and it is not remembered."""
    if turn.message.kind != "tap":
        turn.message, turn.me = replace(turn.message, text=without(turn.message.text)), replace(turn.me, said=without(turn.me.said))


def _of_something_else(text: str, a: int, b: int) -> bool:
    """"The serial number is 98…", but not "their bill is wrong, call 98…"."""
    part = re.split(r"[,;:\n।]|\.\s", text[:a])[-1] + " " + re.split(r"[,;:\n।]|\.\s", text[b:])[0]
    return bool(OTHER.search(part)) and not CLEAR.search(part)


async def _only_a_vendor(me, text: str) -> bool:
    """"FitWorld 98…", and not a word more."""
    rest = without(text)
    if HIDDEN not in rest:
        return False
    async with db.tx(me.tenant) as c:
        return any(not words.split(_name(v.name).sub(" ", rest.replace(HIDDEN, " "))) for v in await vendors.everyone(c))


async def asked(turn: Turn) -> str | None:
    """A vendor's number for an admin who asks for it by the vendor's name. None: the message is about something else."""
    text, me = turn.message.text, turn.me
    async with db.tx(me.tenant) as c:
        named = [(v, m) for v in await vendors.everyone(c) if (m := _name(v.name).search(text))]
    if len(named) != 1:
        return None
    firm, at = named[0]
    if not set(words.split(text[:at.start()] + " " + text[at.end():])) <= ASKS or not WANTED.search(f"{text[:at.start()]}{{}}{text[at.end():]}"):
        return None
    if me.role != "manager":
        return NOT_FOR_STAFF
    if not firm.address:
        return f"I have no number for {firm.name}. Once they agree to get messages from me, send me their number here."
    if not firm.address.startswith(f"{whatsapp.NAME}:"):
        return f"This is a made-up place, so {firm.name} has no real number. I can write to them for you."
    number = f"+{firm.address.split(':', 1)[1]}"
    turn.hidden[number] = HIDDEN
    return f"{firm.name}'s number is {number}"


async def told(turn: Turn) -> str | None:
    """Somebody gives a number, or asks for one. As in `taken`: None if it is neither."""
    given = await taken(turn)
    hide(turn)
    return await asked(turn) if given is None else given


def _name(name: str) -> re.Pattern:
    """Also in small letters, and as two words: "fit world"."""
    return re.compile(r"(?<!\w)" + r"\s*".join(re.escape(ch) for ch in name if not ch.isspace()) + r"(?:['’]?s)?(?!\w)", re.IGNORECASE)
