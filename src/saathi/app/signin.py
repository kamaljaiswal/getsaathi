"""Signing in to the panel: a number, then the code that comes to its WhatsApp. Nobody learns here which numbers we know."""
import asyncio
import logging
import time
from collections import defaultdict

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from pydantic import BaseModel, Field

from agentkit import signin
from agentkit.channels.whatsapp import NAME
from agentkit.identity import Caller
from agentkit.messages import Outbound
from agentkit.storage import db
from saathi.app.settings import settings
from saathi.modules import people
from saathi.modules.people.rules import Member

COOKIE = "saathi"
TRIES = 30                       # in an hour, from one internet address: codes asked for and codes tried
OUT = "Please sign in."
WRONG = "That code is not right, or it is too old. Check it, or ask for a new one."
router = APIRouter()
log = logging.getLogger("saathi")
_tried: dict[str, list[float]] = defaultdict(list)
_going: set[asyncio.Task] = set()                        # a task that nobody holds may vanish


class Number(BaseModel):
    number: str = Field(max_length=30)


class Code(Number):
    code: str = Field(max_length=12)


async def ours(x_saathi: str = Header("")) -> None:
    """Another site can make a browser send our cookie, but not this header."""
    if not x_saathi:
        raise HTTPException(403)


async def here(request: Request) -> tuple[Caller, Member]:
    """Who is signed in, looked up each time: whoever was removed is out with their next click."""
    who = await signin.whose(request.cookies.get(COOKIE, ""))
    if who:
        async with db.tx(who[0]) as c:
            member = await people.member(c, who[1])
            if member and member.active and _may(member.address):
                return await people.get(c, who[1]), member
    raise HTTPException(401, OUT)


def _may(address: str | None) -> bool:
    """Real numbers only while they are on the list. A visitor's made-up person has no number."""
    kind, _, number = (address or "").partition(":")
    return kind == "web" or kind == NAME and number in settings().whatsapp_allowed


def _slow_down(request: Request) -> None:
    who, now = request.client.host if request.client else "", time.monotonic()
    for old in [k for k, times in _tried.items() if now - times[-1] > 3600]:
        del _tried[old]
    recent = [t for t in _tried.get(who, []) if now - t < 3600]
    if len(recent) >= TRIES:
        raise HTTPException(429, "That is enough tries for now. Please try again in an hour.")
    _tried[who] = [*recent, now]


def _address(typed: str) -> str:
    number = "".join(ch for ch in typed if ch.isascii() and ch.isdigit())
    if not 8 <= len(number) <= 15:
        raise HTTPException(422, "Please type the whole number.")
    return f"{NAME}:{number}"


def _later(work) -> None:
    """The answer does not wait for it, or its time would tell which numbers we know."""
    task = asyncio.create_task(work)
    _going.add(task)
    task.add_done_callback(_going.discard)


async def _send(channel, address: str, code: str) -> None:
    cfg = settings()
    got = await channel.send_code(address, code, cfg.code_template, cfg.code_language)
    if got.state != "accepted":
        log.warning("a sign-in code was not sent: %s", got.error)


@router.post("/api/signin/code", dependencies=[Depends(ours)])
async def ask(wanted: Number, request: Request) -> dict:
    channel = request.app.state.whatsapp
    if not channel:
        raise HTTPException(503, "Sign-in is not set up here yet.")
    _slow_down(request)
    address = _address(wanted.number)
    person = await people.at(address) if _may(address) else None
    try:
        code = await signin.new_code(settings().signin_key, address, person and person.tenant, person and person.id)
    except signin.Wait as e:
        raise HTTPException(429, str(e))
    if person:
        _later(_send(channel, address, code))
    return {"ok": True}


@router.post("/api/signin", dependencies=[Depends(ours)])
async def enter(given: Code, request: Request, response: Response) -> dict:
    _slow_down(request)
    address = _address(given.number)
    code = "".join(ch for ch in given.code if ch.isascii() and ch.isdigit())
    who = await signin.check_code(settings().signin_key, address, code) if _may(address) else None
    person = await people.at(address) if who else None
    if not person or (person.tenant, person.id) != who:
        raise HTTPException(401, WRONG)
    await open_for(person, request, response)
    if channel := request.app.state.whatsapp:
        _later(channel.send(Outbound(address, "You signed in to the Saathi panel on a new device. If this was not you, please tell your manager now."), "signin"))
    return {"ok": True}


async def open_for(person: Caller, request: Request, response: Response) -> None:
    await signin.sign_out(request.cookies.get(COOKIE, ""))
    token = await signin.open_session(person.tenant, person.id)
    async with db.tx(person.tenant) as c:
        await db.log(c, person, "signin")
    at_home = request.url.hostname in ("localhost", "127.0.0.1")
    response.set_cookie(COOKIE, token, max_age=signin.SESSION_DAYS * 86400, httponly=True, secure=not at_home, samesite="lax")


@router.post("/api/signout", dependencies=[Depends(ours)])
async def leave(request: Request, response: Response) -> dict:
    await signin.sign_out(request.cookies.get(COOKIE, ""))
    response.delete_cookie(COOKIE)
    return {"ok": True}
