"""What a voice agent may ask us and do, over the phone.

It proves itself with our key. Who is on the line comes from the phone number, never from what is said; every
tool then takes only the pass made here. A vendor can answer about their own repairs and nothing else.
"""
import hmac
import uuid
from dataclasses import replace

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field

from agentkit import passes
from agentkit.channels.whatsapp import NAME
from agentkit.identity import Caller
from agentkit.module import Ask, Gone
from agentkit.storage import db, outbox
from saathi.app.settings import settings
from saathi.modules import assets, complaints, cover, people, vendors

LIVES = 30 * 60                  # one call, with room to spare
PLAIN = "Namaste, main Saathi."        # when we cannot tell who it is
NOBODY = {"role": "unknown", "say": "I do not know this number. Please ask your manager to add you.", "greeting": PLAIN}
# the first words of a call, in their language: hello, then what waits (none, one by name, or how many)
HELLO = {
    "en": ("Hello {name}, Saathi here.",
           ("How can I help?", "{thing} is still open. Is it about that, or something else?",
            "{n} things are still open. Which one, or is it something new?"),
           ("Nothing is waiting from your side.", "It is about {thing}. Which day can you come?",
            "{n} repairs are waiting for you. Which one shall we fix a day for?")),
    "hi": ("नमस्ते {name}, मैं साथी।",
           ("बताइए, क्या मदद चाहिए?", "{thing} का काम अभी बाकी है। उसी के बारे में, या कुछ और?",
            "{n} काम अभी बाकी हैं। किसके बारे में, या कुछ नया है?"),
           ("आपकी तरफ़ से कोई काम बाकी नहीं है।", "{thing} के लिए आप किस दिन आ सकते हैं?",
            "आपके {n} काम बाकी हैं। पहले किसका दिन तय करें?")),
    "kn": ("ನಮಸ್ಕಾರ {name}, ನಾನು ಸಾಥಿ.",
           ("ಹೇಳಿ, ಏನು ಸಹಾಯ ಬೇಕು?", "{thing} ಕೆಲಸ ಇನ್ನೂ ಬಾಕಿ ಇದೆ. ಅದರ ಬಗ್ಗೆಯೇ, ಅಥವಾ ಬೇರೆ ಏನಾದರೂ?",
            "{n} ಕೆಲಸಗಳು ಇನ್ನೂ ಬಾಕಿ ಇವೆ. ಯಾವುದರ ಬಗ್ಗೆ, ಅಥವಾ ಹೊಸದೇನಾದರೂ?"),
           ("ನಿಮ್ಮ ಕಡೆಯಿಂದ ಯಾವ ಕೆಲಸವೂ ಬಾಕಿ ಇಲ್ಲ.", "{thing} ಗಾಗಿ ನೀವು ಯಾವ ದಿನ ಬರಬಹುದು?",
            "ನಿಮ್ಮ {n} ಕೆಲಸಗಳು ಬಾಕಿ ಇವೆ. ಮೊದಲು ಯಾವುದಕ್ಕೆ ದಿನ ನಿಗದಿ ಮಾಡೋಣ?")),
}
NOT_NOW = "I cannot do that on this call."
ACTS = {a.name: a for a in complaints.MODULE.actions}


def ours(authorization: str = Header("")) -> None:
    key = settings().voice_tool_key
    if not key:
        raise HTTPException(404)                 # voice is off
    if not hmac.compare_digest(authorization.encode(), f"Bearer {key}".encode()):
        raise HTTPException(401)


router = APIRouter(prefix="/voice", dependencies=[Depends(ours)])


class Ringing(BaseModel):
    number: str = Field(max_length=600)          # with the country code; or "web:" and our own pass, for the call button


class Said(BaseModel):
    token: str = Field(alias="pass", max_length=600)
    machine: str = Field("", max_length=80)      # needed only when more than one waits


class Day(Said):
    day: str = Field(max_length=40)
    at: str = Field("", max_length=20)


class Words(Said):
    words: str = Field("", max_length=300)


@router.post("/caller")
async def caller(who: Ringing) -> dict:
    """Asked before the agent speaks: who is this, and what is open for them?"""
    if who.number.startswith("web:"):
        return await _on_the_web(who.number[4:])
    number = "".join(ch for ch in who.number if ch.isascii() and ch.isdigit())
    if number not in settings().whatsapp_allowed:            # the same approved numbers as for chat
        return NOBODY
    address = f"{NAME}:{number}"                             # as a number is kept
    found = [person] if (person := await people.at(address)) else await vendors.at(address)
    mine = [(me, await _open(me)) for me in found]
    busy = [(me, jobs) for me, jobs in mine if jobs]
    if not found or len(busy) > 1:                           # two places wait for them: a person must sort it out
        return NOBODY if not found else {"role": "unclear", "say": "Please answer on WhatsApp, where I can show you which place it is.",
                                         "greeting": PLAIN}
    return _known(*(busy[0] if busy else mine[0]))


def pass_key() -> str:
    """Ours and this server's own, so a pass made on one server means nothing on another."""
    return f"{settings().voice_tool_key}:{settings().signin_key}"


def greeting(me: Caller, jobs: list[str]) -> str:
    """By name, and about their own open work. Each job starts with the thing's name."""
    hello, team, vendor = HELLO.get(me.language[:2], HELLO["en"])
    after = (vendor if me.role == "vendor" else team)[min(len(jobs), 2)]
    return f"{hello} {after}".format(name=me.name, thing=jobs[0].split(":")[0] if jobs else "", n=len(jobs))


def _known(me: Caller, jobs: list[str]) -> dict:
    token = passes.make(pass_key(), LIVES, t=me.tenant, i=me.id, r=me.role)
    return {"role": me.role, "name": me.name, "language": me.language, "open": "; ".join(jobs), "pass": token,
            "greeting": greeting(me, jobs)}


async def _on_the_web(token: str) -> dict:
    """From the call button: the pass was made by us, from the visitor's own copy."""
    who = passes.read(pass_key(), token)
    if not who:
        return NOBODY
    async with db.tx(who["t"]) as c:
        me = await _the_vendor(c, who) if who["r"] == "vendor" else await people.get(c, who["i"])
    return _known(me, await _open(me))


async def _the_vendor(c, who: dict) -> Caller:
    firm = await vendors.get(c, who["i"])
    return Caller(who["t"], firm.id, firm.name, "vendor", firm.address or "", firm.language)


async def _open(me: Caller) -> list[str]:
    async with db.tx(me.tenant) as c:
        waiting = await (complaints.waiting(c, me.id) if me.role == "vendor" else complaints.unfinished(c, me))
        names = {a.id: a.name for a in await assets.everything(c)}
        firms = {v.id: v.name for v in await vendors.everyone(c)}
    return [f"{names[x.asset]}: {x.problem}" + ("" if me.role == "vendor" else f", {complaints.progress(x, firms.get(x.vendor))}") for x in waiting]


async def _vendor(c, said: Said, who: dict) -> tuple[Caller, dict | str]:
    """The vendor on the line, and which repair they mean; or what to ask them."""
    me = await _the_vendor(c, who)
    waiting = await complaints.waiting(c, me.id)
    everything = await assets.everything(c)
    if said.machine:
        named = {a.id for a in assets.find(said.machine, everything)}
        waiting = [x for x in waiting if x.asset in named]
    names = sorted({a.name for a in everything if a.id in {x.asset for x in waiting}})
    if len(names) != 1:
        return me, f"Which one: {' or '.join(names)}?" if names else "There is no such repair waiting for you."
    return me, {"complaint": waiting[-1].id}


def _who(said: Said) -> dict:
    who = passes.read(pass_key(), said.token)
    if not who or who["r"] != "vendor":
        raise HTTPException(403, NOT_NOW)
    return who


async def _answer(said: Said, action: str, data: dict) -> dict:
    """The agent has read it back and heard a yes. The same rules as in the chat decide whether it can be noted."""
    who = _who(said)
    async with db.tx(who["t"]) as c:
        me, job = await _vendor(c, said, who)
        if isinstance(job, str):
            return {"done": False, "say": job}
        ready = await ACTS[action].prepare(c, me, data | job)
        if isinstance(ready, (Ask, Gone)):
            return {"done": False, "say": spoken(ready)}
        await _send(c, me, await ACTS[action].apply(c, me, ready.data))
        await db.log(c, me, action, by="voice", **job)
    return {"done": True, "say": "Thank you. I have told them."}


def spoken(reply: Ask | Gone) -> str:
    return reply.question if isinstance(reply, Ask) else reply.text


async def _send(c, me: Caller, out: list) -> None:
    """To the others only: the one on the line has just heard it."""
    await outbox.put(c, me.tenant, f"voice:{uuid.uuid4().hex}", [o for o in out if o.to != me.address])


@router.post("/things")
async def things(said: Said) -> dict:
    """For staff and managers: how many things there are, or how one of them stands. Never a price."""
    who = passes.read(pass_key(), said.token)
    if not who or who["r"] == "vendor":
        raise HTTPException(403, NOT_NOW)
    async with db.tx(who["t"]) as c:
        everything, broken = await assets.everything(c), await complaints.broken(c)
        down = {i for i, status in broken.items() if status != "fixed"}
        if not said.machine:
            names = ", ".join(a.name for a in everything if a.id in down)
            return {"say": f"There are {len(everything)} things on record. " + (f"Broken now: {names}." if names else "Nothing is broken now.")}
        if gone := await assets.gone(c, said.machine):
            return {"say": gone}
        found = assets.find(said.machine, everything)
        if len(found) != 1:
            return {"say": f"Which one: {' or '.join(a.name for a in found[:3])}?" if found else "I do not find that one in the records."}
        a = found[0]
        stands = cover.phrase(await cover.decide(c, a.id, None), None)
    return {"say": f"{a.name}, {a.place or 'place not noted'}. {'It is reported broken. ' if a.id in down else ''}{stands}"}


@router.post("/visit_day")
async def visit_day(said: Day) -> dict:
    today = await _today(said)
    day = complaints.find_day(said.day, today)
    if not day:
        return {"done": False, "say": "Which day can you come?"}
    asked = f"{said.at} baje" if said.at.strip().isdecimal() else said.at      # "4" alone, in the field for the hour
    at = complaints.find_time(f"{said.day} {asked}") or complaints.find_time(asked)      # "tomorrow at 4 pm" may come as the day
    out = await _answer(said, "complaints.visit", {"said": said.day, "day": day.isoformat()} | ({"at": at.isoformat()} if at else {}))
    # the date and hour are worked out here, never by the agent, and said aloud so a slip is heard
    hour = f" at {complaints.hour(at)}" if at else ""
    return out | {"say": f"Noted for {day:%A} {day.day} {day:%B}{hour}. I have told them."} if out["done"] else out


async def _today(said: Said):
    async with db.tx(_who(said)["t"]) as c:
        return await db.today(c)


@router.post("/visit_refused")
async def visit_refused(said: Words) -> dict:
    return await _answer(said, "complaints.refuse", {"said": said.words})


@router.post("/visit_unsure")
async def visit_unsure(said: Words) -> dict:
    """Nothing is booked. The managers read what was said."""
    who = _who(said)
    async with db.tx(who["t"]) as c:
        me, _ = await _vendor(c, said.model_copy(update={"machine": ""}), who)
        await _send(c, me, await complaints.pass_on(c, me, said.words or "I will tell you the day later."))
        await db.log(c, me, "complaints.unsure", by="voice")
    return {"done": True, "say": "Thank you. I will tell them."}


@router.post("/wrong_number")
async def wrong_number(said: Said) -> dict:
    who = _who(said)
    async with db.tx(who["t"]) as c:
        me, _ = await _vendor(c, said, who)
        note = await complaints.pass_on(c, me, "Wrong number.")
        told = [replace(o, text=f"The number saved for {me.name} is not theirs. Please check it.") for o in note]
        await _send(c, me, told)
        await db.log(c, me, "complaints.wrong_number", by="voice")
    return {"done": True, "say": "Sorry for the trouble."}
