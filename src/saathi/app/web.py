"""The simulation, at /simulation: a visitor gets their own copy of a made-up place and plays everybody in it.

Their people have addresses like "web:<visitor>:<key>", so nothing written here can reach a real phone.
"""
import asyncio
import hashlib
import secrets
import time
import uuid
from collections import defaultdict
from pathlib import Path

import yaml
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import FileResponse, RedirectResponse
from pydantic import BaseModel, Field

from agentkit import memory as kept, signin
from agentkit.channels import web
from agentkit.messages import Inbound
from agentkit.storage import db
from saathi.app import sample
from saathi.app.board import board
from saathi.app.settings import settings
from saathi.modules import people, vendors

PAGE = Path(__file__).parent / "page"
PLACES = Path(__file__).parents[3] / "sample"
COOKIE = "visitor"
HOURS = 24                       # then the copy is deleted
MESSAGES = 40                    # for one visitor
STARTS = 10                      # in an hour, from one address
A_DAY = 1500                     # messages from all visitors: what we are ready to pay for
SAFE = {"Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self';"
                                   " base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
        "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", "Cache-Control": "no-cache"}
router = APIRouter()
_one_by_one = asyncio.Lock()     # counting and adding belong together
_started: dict[str, list[float]] = defaultdict(list)


class Start(BaseModel):
    place: str = Field(max_length=40)


class Say(BaseModel):
    who: str = Field(max_length=40)
    text: str = Field(min_length=1, max_length=500)
    tap: bool = False


def places() -> dict[str, dict]:
    """Every file in sample/, the main one first. A new kind of place shows up here by itself."""
    found = {f.stem: yaml.safe_load(f.read_text()) for f in sorted(PLACES.glob("*.yaml"))}
    return dict(sorted(found.items(), key=lambda p: not p[1].get("main")))


def _visitor(request: Request) -> str:
    """The database keeps only a hash, so whoever reads it cannot become a visitor."""
    return hashlib.sha256(request.cookies.get(COOKIE, "").encode()).hexdigest()[:32]


async def _tenant(request: Request) -> tuple[str, int | None]:
    visitor = _visitor(request)
    if not request.cookies.get(COOKIE):
        return visitor, None
    async with db.tx() as c:
        return visitor, (await db.one(c, "select visitor_tenant(%s) as id", visitor))["id"]


async def _cast(c) -> list[dict]:
    """Everybody in the copy who can write, by role. A vendor added in a chat has only a name."""
    return [{"address": p.address, "name": p.name, "role": p.role} for p in await people.everyone(c)] + [
        {"address": v.address, "name": v.name, "role": "vendor"} for v in await vendors.everyone(c) if v.address]


@router.get("/")
async def front_door() -> RedirectResponse:
    return RedirectResponse("/simulation")


@router.get("/simulation")
async def page() -> FileResponse:
    return FileResponse(PAGE / "index.html", headers=SAFE)


@router.get("/page/{name}")
async def part(name: str) -> FileResponse:
    if name not in ("app.js", "app.css"):
        raise HTTPException(404)
    return FileResponse(PAGE / name, headers=SAFE)


@router.get("/demo/places")
async def choices() -> list[dict]:
    return [{"id": id, "name": p["place"], "about": p.get("about", ""), "things": len(p["assets"])} for id, p in places().items()]


@router.post("/demo/start")
async def start(wanted: Start, request: Request, response: Response) -> dict:
    if wanted.place not in places():
        raise HTTPException(404, "There is no such place.")
    if not settings().has_sarvam_key:
        raise HTTPException(503, "The demo is resting. Please come back later.")
    who, now = request.client.host if request.client else "", time.monotonic()
    for old in [k for k, times in _started.items() if now - times[-1] > 3600]:
        del _started[old]
    recent = [t for t in _started.get(who, []) if now - t < 3600]
    if len(recent) >= STARTS:
        raise HTTPException(429, "That is enough new starts for now. Please try again in an hour.")
    _started[who] = [*recent, now]
    ticket = secrets.token_urlsafe(32)
    visitor = hashlib.sha256(ticket.encode()).hexdigest()[:32]
    await asyncio.to_thread(sample.load, settings().owner_url, PLACES / f"{wanted.place}.yaml", f"web:{visitor}", visitor, hours=HOURS)
    at_home = request.url.hostname in ("localhost", "127.0.0.1")
    response.set_cookie(COOKIE, ticket, max_age=HOURS * 3600, httponly=True, secure=not at_home, samesite="strict")
    return {"ok": True}


@router.post("/demo/send")
async def send(said: Say, request: Request) -> dict:
    visitor, tenant = await _tenant(request)
    if not tenant:
        raise HTTPException(401, "This copy has ended. Please start again.")
    sender = f"web:{visitor}:{said.who}"
    text = said.text.strip()
    if not text:
        raise HTTPException(422, "Please write something.")
    async with _one_by_one:
        async with db.tx(tenant) as c:
            cast = [p["address"] for p in await _cast(c)]
            if sender not in cast:
                raise HTTPException(404, "There is nobody of that name here.")
            used = (await db.one(c, "select count(*) as n from inbound where sender = any(%s)", cast))["n"]
            today = (await db.one(c, "select count(*) as n from inbound where sender like 'web:%' and created_at > now() - interval '1 day'"))["n"]
        if used >= MESSAGES:
            raise HTTPException(429, f"This copy has used its {MESSAGES} messages. You can start a new one.")
        if today >= A_DAY:
            raise HTTPException(429, "The demo has had enough for today. Please come back tomorrow.")
        await request.app.state.talk.receive(Inbound(f"web-{uuid.uuid4().hex}", sender, "tap" if said.tap else "text", text))
    return {"left": MESSAGES - used - 1}


@router.get("/demo/state")
async def state(request: Request, response: Response, seen: str = "") -> dict:
    """Everything the page shows, or only "same" if nothing is new."""
    response.headers["Cache-Control"] = "no-store"
    visitor, tenant = await _tenant(request)
    if not tenant:
        return {"started": False}
    async with db.tx(tenant) as c:
        cast = await _cast(c)
        addresses = [p["address"] for p in cast]
        mark = await web.mark(c, addresses)
        if mark == seen:
            return {"started": True, "same": True}
        name = (await db.one(c, "select name from tenant where id = %s", tenant))["name"]
        talk = await web.talk(c, addresses)
        manager = (await people.managers(c))[0]
        shown = await board(c, manager)
    key = lambda address: address.rsplit(":", 1)[1]  # noqa: E731
    tries = next((p.get("try", {}) for p in places().values() if p["place"] == name), {})
    return {"started": True, "mark": mark, "place": name, "board": shown, "left": MESSAGES - sum(m["mine"] for m in talk),
            "people": [{"key": key(p["address"]), "name": p["name"], "role": p["role"], "try": tries.get(key(p["address"]), [])} for p in cast],
            "talk": [m | {"who": key(m["who"])} for m in talk]}


async def clean(memory) -> None:
    """Delete the copies that are too old, with everything that was said in them."""
    await signin.clean()
    async with db.tx() as c:
        old = [r["id"] for r in await db.rows(c, "select id from tenants() where visitor is not null and expired")]
    for tenant in old:
        async with db.tx(tenant) as c:
            threads = [f"{tenant}:{p.id}" for p in await people.everyone(c)]
        for thread in threads:
            await kept.forget(memory, thread)
        async with db.tx() as c:
            await c.execute("select drop_visitor(%s)", (tenant,))
