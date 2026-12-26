"""A phone number in a message. Code takes it out before any model reads the message, and it is kept only as a vendor's."""
import re
from dataclasses import replace
from datetime import datetime, timezone

from fastapi import HTTPException

from agentkit import drafts
from agentkit.graph import Turn
from agentkit.storage import db
from saathi.app import team, words
from saathi.app.settings import settings
from saathi.modules import people, vendors

LOOKS = re.compile(r"(?<![\w+])\+?\d(?:[\s().-]{0,2}\d){9,14}(?!\w)")
PHONE = re.compile(r"\b(numbers?|phone|mobile|whats\s?app|contact|cell|no)\b|नंबर|नम्बर|फ़?ोन|मोबाइल|ನಂಬರ್|ಫೋನ್|ಮೊಬೈಲ್", re.IGNORECASE)
OTHER = re.compile(r"\b(serial|invoice|bill|model|order|receipt|account|gst\w*|barcode|sr)\b", re.IGNORECASE)      # a number of something else
SHORT = 8                        # words beside the number: more, and the message is about something else
HIDDEN = "(a phone number)"
ONLY_ADMIN = "Only an admin can give me a vendor's number."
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
    if not found or OTHER.search(text) or not (PHONE.search(text) or found & settings().whatsapp_allowed):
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
