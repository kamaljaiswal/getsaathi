"""A voice note in the simulation. As on WhatsApp it becomes words, and is then handled like typed ones. The sound is not kept."""
import io
import time
import wave
from collections import Counter

from fastapi import APIRouter, HTTPException, Query, Request

from agentkit.sarvam.speech import Unheard
from agentkit.storage import db
from saathi.app import web
from saathi.app.hearing import MOST
from saathi.app.phrases import NOT_HEARD
from saathi.app.settings import settings

RATE = 16000                     # what the page's recorder sends: one channel, 16 bit
SHORTEST, LONGEST = 0.4, 30.5    # seconds. Sarvam hears up to 30
BIGGEST = int(LONGEST * RATE * 2) + 1000
NOTES = 20                       # tries of one copy, heard or not: each costs money
NOTES_A_DAY = 400                # of all visitors
router = APIRouter()
_tried: Counter = Counter()      # (day, tenant), and (day, None) for all


@router.post("/demo/voice-note")
async def send_note(request: Request, who: str = Query(max_length=40)) -> dict:
    """The sound itself is the body."""
    if request.headers.get("content-type", "") != "audio/wav":
        raise HTTPException(415, "Please record a voice note.")
    visitor, tenant = await web._tenant(request)
    if not tenant:                                       # before any work on it
        raise HTTPException(401, web.ENDED)
    async with db.tx(tenant) as c:
        if f"web:{visitor}:{who}" not in [p["address"] for p in await web._cast(c)]:
            raise HTTPException(404, "There is nobody of that name here.")
    raw = bytearray()
    async for piece in request.stream():
        raw += piece
        if len(raw) > BIGGEST:
            raise HTTPException(413, NOT_HEARD)
    if not _is_a_note(bytes(raw)):
        raise HTTPException(422, NOT_HEARD)
    if not settings().has_sarvam_key:
        raise HTTPException(503, "The demo is resting. Please come back later.")
    _count(tenant)
    try:
        said = (await request.app.state.talk.ear(bytes(raw)))[:MOST]
    except Unheard:
        raise HTTPException(422, NOT_HEARD) from None
    return await web._came(request, who, "text", said, heard=True)


def _is_a_note(raw: bytes) -> bool:
    try:
        with wave.open(io.BytesIO(raw)) as sound:
            length = len(sound.readframes(sound.getnframes())) / 2 / RATE      # what is there, not what it says
            return (sound.getnchannels(), sound.getsampwidth(), sound.getframerate()) == (1, 2, RATE) and SHORTEST <= length <= LONGEST
    except (wave.Error, EOFError):
        return False


def _count(tenant: int) -> None:
    day = int(time.time() // 86400)
    for old in [k for k in _tried if k[0] != day]:
        del _tried[old]
    if _tried[day, tenant] >= NOTES:
        raise HTTPException(429, f"This copy has used its {NOTES} voice notes. You can still write.")
    if _tried[day, None] >= NOTES_A_DAY:
        raise HTTPException(429, "The demo has heard enough voice notes for today. You can still write.")
    _tried[day, tenant] += 1
    _tried[day, None] += 1
