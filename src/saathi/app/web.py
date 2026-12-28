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

from fastapi import APIRouter, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse, RedirectResponse
from pydantic import BaseModel, Field

from agentkit import memory as kept, photos, signin
from agentkit.channels import web
from agentkit.messages import Inbound
from agentkit.storage import db, files
from saathi.app import morning, sample
from saathi.app.board import board
from saathi.app.settings import settings
from saathi.modules import assets, cover, people, vendors

PAGE = Path(__file__).parent / "page"
PLACES = Path(__file__).parents[3] / "sample"
COOKIE = "visitor"
HOURS = 24                       # then the copy is deleted
HISTORY = True                   # a visitor's copy also has some repairs of the past
MESSAGES = 40                    # for one visitor
STARTS = 10                      # in an hour, from one address
PHOTOS = 5                       # of these. Each costs about a rupee to read
PHOTOS_A_DAY = 150
ENDED = "This copy has ended. Please start again."
A_DAY = 1500                     # messages from all visitors: what we are ready to pay for
SAFE = {"Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; media-src 'self'; frame-src https://www.youtube-nocookie.com;"
                                   " base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
        "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", "Cache-Control": "no-cache"}
PRIVATE = {"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff", "Content-Security-Policy": "default-src 'none'"}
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
    found = {f.stem: sample.read(f) for f in sorted(PLACES.glob("*.yaml"))}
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
    if name not in ("app.js", "app.css", "mark.svg", "call.js", "mic.js", "note.js", "scene.js", "inside.js", "cloud.js", "play.js", "report.js", "real-test.png", "voice-flow.jpg", "panel.png", "video.js"):
        raise HTTPException(404)
    return FileResponse(PAGE / name, headers=SAFE)


@router.get("/demo/places")
async def choices() -> list[dict]:
    return [{"id": id, "name": p["place"], "about": p.get("about", ""), "things": len(p["assets"]), "question": p.get("question", ""), "story": p.get("story"), "scenes": p.get("scenes", []),
             "people": [{"key": w["key"], "name": w["name"], "role": w.get("role", "vendor")} for w in [*p["people"], *p.get("vendors", [])]]} for id, p in places().items()]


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
    await asyncio.to_thread(sample.load, settings().owner_url, PLACES / f"{wanted.place}.yaml", f"web:{visitor}", visitor, hours=HOURS, history=HISTORY)
    at_home = request.url.hostname in ("localhost", "127.0.0.1")
    response.set_cookie(COOKIE, ticket, max_age=HOURS * 3600, httponly=True, secure=not at_home, samesite="strict")
    return {"ok": True}


@router.post("/demo/send")
async def send(said: Say, request: Request) -> dict:
    if not said.text.strip():
        raise HTTPException(422, "Please write something.")
    return await _came(request, said.who, "tap" if said.tap else "text", said.text.strip())


@router.post("/demo/photo")
async def send_photo(request: Request, who: str = Query(max_length=40), text: str = Query("", max_length=500)) -> dict:
    """The photo itself is the body. We keep a clean copy, never the file as it came."""
    if not request.headers.get("content-type", "").startswith("image/"):
        raise HTTPException(415, "Please choose a photo.")
    raw = bytearray()
    async for piece in request.stream():
        raw += piece
        if len(raw) > photos.BIGGEST:
            raise HTTPException(413, "This photo is too big.")
    if not (await _tenant(request))[1]:                  # before any work on it
        raise HTTPException(401, ENDED)
    try:
        photo = await asyncio.to_thread(photos.clean, bytes(raw))
    except photos.NoPhoto:
        raise HTTPException(422, "I could not open this photo. Please choose a JPEG or PNG.") from None
    return await _came(request, who, "photo", text.strip(), photo)


async def _came(request: Request, who: str, kind: str, text: str, photo: bytes | None = None, heard: bool = False) -> dict:
    """Keep what somebody in the copy wrote, if there is still room for it."""
    visitor, tenant = await _tenant(request)
    if not tenant:
        raise HTTPException(401, ENDED)
    sender, id = f"web:{visitor}:{who}", f"web-{uuid.uuid4().hex}"
    count = "select count(*) as n, count(*) filter (where payload ->> 'kind' = 'photo') as photos from inbound where"
    async with _one_by_one:
        async with db.tx(tenant) as c:
            cast = [p["address"] for p in await _cast(c)]
            if sender not in cast:
                raise HTTPException(404, "There is nobody of that name here.")
            used = await db.one(c, f"{count} sender = any(%s)", cast)
            today = await db.one(c, f"{count} sender like %s and created_at > now() - interval '1 day'", "web:%")
            if used["n"] >= MESSAGES:
                raise HTTPException(429, f"This copy has used its {MESSAGES} messages. You can start a new one.")
            if photo and used["photos"] >= PHOTOS:
                raise HTTPException(429, f"This copy has used its {PHOTOS} photos. You can still write.")
            if today["n"] >= A_DAY or photo and today["photos"] >= PHOTOS_A_DAY:
                raise HTTPException(429, "The demo has had enough for today. Please come back tomorrow.")
            if photo:
                await files.keep(c, tenant, id, photo)
        await request.app.state.talk.receive(Inbound(id, sender, kind, text, heard=heard))
    return {"left": MESSAGES - used["n"] - 1}


@router.post("/demo/morning")
async def next_morning(request: Request) -> dict:
    """What the real app does by itself every day. In a copy, a button does it."""
    _, tenant = await _tenant(request)
    if not tenant:
        raise HTTPException(401, ENDED)
    if not await morning.one_place(tenant):
        raise HTTPException(409, "No new reminder now. If the manager has a question waiting, answer it in their chat.")
    return {"ok": True}


@router.get("/demo/photo/{message}")
async def photo_of(message: str, request: Request) -> Response:
    """A photo from their own chat. Another visitor's is not found."""
    _, tenant = await _tenant(request)
    if tenant:
        async with db.tx(tenant) as c:
            kept = await files.of(c, message)
        if kept and kept["photo"]:
            return Response(bytes(kept["photo"]), media_type="image/jpeg", headers=PRIVATE)
    raise HTTPException(404)


@router.get("/demo/papers/{name}")
async def made_up_paper(name: str) -> FileResponse:
    """A made-up card to try it with."""
    if name not in {f.name for f in (PLACES / "papers").glob("*.png")}:
        raise HTTPException(404)
    return FileResponse(PLACES / "papers" / name, headers=SAFE)


@router.get("/demo/state")
async def state(request: Request, response: Response, seen: str = "") -> dict:
    """Everything the page shows, or only "same" if nothing is new."""
    from saathi.app import aloud                           # it imports this module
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
        place = await db.one(c, "select t.name, t.brand, s.voice_replies from tenant t left join place_setting s on s.tenant = t.id where t.id = %s", tenant)
        name = place["name"]
        talk = await web.talk(c, addresses)
        manager = (await people.managers(c))[0]
        shown = await board(c, manager)
    key = lambda address: address.rsplit(":", 1)[1]  # noqa: E731
    sample_ = next((p for p in places().values() if p["place"] == name), {})
    tries = sample_.get("try", {})
    return {"started": True, "mark": mark, "place": name, "brand": place["brand"], "speak": bool(place["voice_replies"]), "board": shown, "left": MESSAGES - sum(m["mine"] for m in talk),
            "people": [{"key": key(p["address"]), "name": p["name"], "role": p["role"], "try": tries.get(key(p["address"]), [])} for p in cast],
            "talk": [aloud.marked(m) | {"who": key(m["who"])} for m in talk]}


async def clean(memory) -> None:
    """Delete the copies that are too old, with everything that was said in them, and photos that nobody agreed to."""
    await signin.clean()
    async with db.tx() as c:
        all_ = await db.rows(c, "select id, visitor is not null and expired as old from tenants()")
    for place in all_:
        async with db.tx(place["id"]) as c:
            await files.forget_unused(c, [k.file for k in await cover.papers(c) if k.file] + [b["invoice_file"] for b in (await assets.all_bought(c)).values() if b["invoice_file"]])
    old = [r["id"] for r in all_ if r["old"]]
    for tenant in old:
        async with db.tx(tenant) as c:
            threads = [f"{tenant}:{p.id}" for p in await people.everyone(c)]
        for thread in threads:
            await kept.forget(memory, thread)
        async with db.tx() as c:
            await c.execute("select drop_visitor(%s)", (tenant,))
