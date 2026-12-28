"""A reply can be heard: for whoever spoke and may not read. In the simulation with a button; on WhatsApp it comes by itself (spoken.py).
The sound is kept only for a while, in memory."""
import re
import time
from collections import Counter, OrderedDict

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel

from agentkit.identity import Caller
from agentkit.sarvam.aloud import VOICES, Bulbul, Unsaid
from agentkit.storage import db
from saathi.app import numbers, tongues, web
from saathi.app.settings import settings
from saathi.app.signin import here, ours

HEARD = 20                       # new sounds of one copy: each costs money
HEARD_A_DAY = 400                # of all visitors
KEPT = 100                       # sounds in memory, so that hearing one again costs nothing
NOT_THIS = "I cannot read this one aloud."
router = APIRouter()
voice = Bulbul()
_made: Counter = Counter()       # (day, tenant), and (day, None) for all
_kept: OrderedDict[tuple[int, int], bytes] = OrderedDict()


def language(text: str) -> str | None:
    """By its letters. None: a language that has no voice."""
    if tongues.ASSAMESE.search(text) or tongues.NEPALI.search(text):
        return None
    for code, letters in tongues.NATIVE.items():
        if letters.search(text):
            code = "mr" if code == "hi" and tongues.MARATHI.search(text) else code
            return code if code in VOICES else None
    return "en"


def plain(text: str) -> str:
    """Without the signs that are for the eye, and without a phone number: the voice is a model too."""
    return numbers.without(re.sub(r"^- ", "", text.replace("*", ""), flags=re.M).strip())


def marked(message: dict) -> dict:
    """A reply with no voice for its language says so, and gets no button to hear it."""
    mute = not message["mine"] and not language(plain(message.get("text") or ""))
    return message | {"mute": True} if mute else message


class Switch(BaseModel):
    on: bool


async def is_on(c) -> bool:
    """Off until an admin of the place switches it on. `c` is open for their tenant."""
    row = await db.one(c, "select voice_replies from place_setting")
    return bool(row and row["voice_replies"])


@router.get("/api/voice-replies")
async def setting(signed=Depends(here)) -> dict:
    async with db.tx(signed[0].tenant) as c:
        return {"on": await is_on(c)}


@router.post("/api/voice-replies", dependencies=[Depends(ours)])
async def switch(given: Switch, signed=Depends(here)) -> dict:
    who: Caller = signed[0]
    if who.role != "manager":
        raise HTTPException(403, "Only an admin can change this.")
    async with db.tx(who.tenant) as c:
        await c.execute("insert into place_setting (tenant, voice_replies) values (%s, %s)"
                        " on conflict (tenant) do update set voice_replies = excluded.voice_replies", (who.tenant, given.on))
        await db.log(c, who, "setting", voice_replies=given.on)
    return {"on": given.on}


@router.get("/demo/speech/{message}")
async def speech(message: str, request: Request) -> Response:
    """One of the replies in their own copy, read aloud. Another visitor's is not found."""
    _, tenant = await web._tenant(request)
    number = message.removeprefix("out-")
    if not tenant or not (number.isascii() and number.isdigit() and len(number) < 18):
        raise HTTPException(404)
    async with db.tx(tenant) as c:
        if not await is_on(c):
            raise HTTPException(404)
        mine = [p["address"] for p in await web._cast(c)]
        row = await db.one(c, "select coalesce(body -> 'said', body) ->> 'text' as text from outbound"
                              " where id = %s and recipient = any(%s) and sent_at is not null", int(number), mine)
    if not row:
        raise HTTPException(404)
    key = (tenant, int(number))
    if key not in _kept:
        text = plain(row["text"])
        spoken_in = language(text)
        if not text or not spoken_in:
            raise HTTPException(422, NOT_THIS)
        if not settings().has_sarvam_key:
            raise HTTPException(503, "The demo is resting. Please come back later.")
        _count(tenant)
        try:
            _kept[key] = await voice(text, spoken_in)
        except Unsaid:
            raise HTTPException(503, NOT_THIS) from None
        while len(_kept) > KEPT:
            _kept.popitem(last=False)
    return Response(_kept[key], media_type="audio/mpeg", headers=web.PRIVATE)


def _count(tenant: int) -> None:
    day = int(time.time() // 86400)
    for old in [k for k in _made if k[0] != day]:
        del _made[old]
    if _made[day, tenant] >= HEARD:
        raise HTTPException(429, f"This copy has used its {HEARD} spoken replies. You can still read.")
    if _made[day, None] >= HEARD_A_DAY:
        raise HTTPException(429, "The demo has spoken enough for today. You can still read.")
    _made[day, tenant] += 1
