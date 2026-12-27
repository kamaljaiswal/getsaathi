"""The Reports page: ask for one, carry on working, then look at it and take it along. For admins, because it shows what things cost."""
import asyncio
import time
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field

from agentkit import photos
from agentkit.identity import Caller
from agentkit.storage import db
from saathi.app import reporter, web
from saathi.app.checks import NOT_HERE, admin, plain
from saathi.app.home import question
from saathi.app.repairs import zone
from saathi.app.settings import settings
from saathi.app.signin import ours
from saathi.modules import people, reports

router = APIRouter()
A_DAY, MADE_UP_A_DAY = 10, 3     # for each place: a report costs money
ALL_MADE_UP = 40                 # in a day, for all made-up places together: anybody can start another one
RESTING = "Reports are not set up here yet."
_made: list[float] = []          # when; one process serves the app


class Wish(BaseModel):
    name: str = Field(max_length=60)
    line: str = Field("", max_length=100)
    colour: str = Field(pattern=r"^#[0-9a-fA-F]{6}$")
    weekly: bool = False


def on() -> bool:
    return bool(settings().report_agent and settings().has_sarvam_key)


async def _made_up(c, tenant: int) -> bool:
    return (await db.one(c, "select visitor is not null as v from tenant where id = %s", tenant))["v"]


async def _begin(me: Caller) -> None:
    if not on():
        raise HTTPException(503, RESTING)
    async with db.tx(me.tenant) as c:
        await c.execute("select pg_advisory_xact_lock(hashtext(%s))", (f"report:{me.tenant}",))     # so two at once cannot pass the count
        visitor = await _made_up(c, me.tenant)
        if await reports.lately(c) >= (MADE_UP_A_DAY if visitor else A_DAY):
            raise HTTPException(429, "That is enough reports for one day.")
        _made[:] = [t for t in _made if time.monotonic() - t < 86400]
        if visitor and len(_made) >= ALL_MADE_UP:
            raise HTTPException(429, "The demo has made enough reports for today. Please come back tomorrow.")
        id = await reporter.begin(c, me)
        if not id:
            raise HTTPException(409, "A report is being made already.")
        await db.log(c, me, "report", asked=id)
        if visitor:
            _made.append(time.monotonic())


def _file(id: int, raw: bytes | None, download: bool) -> Response:
    if not raw:
        raise HTTPException(404, NOT_HERE)
    return Response(raw, media_type="application/pdf", headers=web.PRIVATE | {"Content-Disposition": f'{"attachment" if download else "inline"}; filename="weekly-report-{id}.pdf"'})


@router.get("/api/reports")
async def page(response: Response, who: Caller = Depends(admin)) -> dict:
    response.headers["Cache-Control"] = "no-store"
    async with db.tx(who.tenant) as c:
        where, names = await zone(c, who), {p.id: p.name for p in await people.everyone(c)}
        look = await reports.look(c, who.tenant, web.PLACES / "photos")
        when = lambda t: f"{t.astimezone(where):%-d %b %Y, %-I:%M %p}" if t else ""  # noqa: E731
        return {"on": on(), "look": {"name": look.name, "line": look.line, "colour": look.colour, "logo": look.logo, "own_logo": look.own_logo, "weekly": look.weekly},
                "reports": [{"id": r.id, "week": r.figures["week"], "state": "making" if r.state == "waiting" else r.state, "again": r.tries > 1, "asked": when(r.created_at), "done": when(r.done_at),
                             "by": names.get(r.asked_by, "Somebody who has left") if r.asked_by else "", "totals": r.figures["this_week"]} for r in await reports.recent(c)],
                "question": await question(c, who)}


@router.post("/api/reports", dependencies=[Depends(ours)])
async def make(who: Caller = Depends(admin)) -> dict:
    await _begin(who)
    return {"told": ["The report is being made. You can go on working: it will be in the list below."]}


@router.get("/api/reports/{id}/pdf")
async def pdf(id: int, download: bool = False, who: Caller = Depends(admin)) -> Response:
    async with db.tx(who.tenant) as c:
        return _file(id, await reports.pdf(c, id), download)


@router.post("/api/reports/look", dependencies=[Depends(ours)])
async def dress(wish: Wish, who: Caller = Depends(admin)) -> dict:
    name, line = plain(wish.name, "a name", 2), plain(wish.line, "the line")
    if not reports.clear_enough(wish.colour):
        raise HTTPException(422, "This colour is too light to read on white paper. Please choose a darker one.")
    async with db.tx(who.tenant) as c:
        await reports.save(c, who.tenant, name=name, line=line, colour=wish.colour.lower(), weekly=wish.weekly)
        await db.log(c, who, "report", look=True)
    return {"told": ["Saved. The next report will look like this."]}


@router.post("/api/reports/logo", dependencies=[Depends(ours)])
async def logo(request: Request, who: Caller = Depends(admin)) -> dict:
    """The file itself is the body. We keep a small clean copy, never the file as it came."""
    raw = bytearray()
    async for piece in request.stream():
        raw += piece
        if len(raw) > photos.BIGGEST:
            raise HTTPException(413, "This file is too big.")
    try:
        small = await asyncio.to_thread(photos.logo, bytes(raw))
    except photos.NoPhoto:
        raise HTTPException(422, "I could not open this. Please choose a PNG or a JPEG.") from None
    async with db.tx(who.tenant) as c:
        await reports.save(c, who.tenant, logo=small)
        await db.log(c, who, "report", logo=True)
    return {"told": ["The logo is saved."]}


@router.post("/api/reports/logo/remove", dependencies=[Depends(ours)])
async def no_logo(who: Caller = Depends(admin)) -> dict:
    async with db.tx(who.tenant) as c:
        await reports.save(c, who.tenant, logo=None)
        await db.log(c, who, "report", logo=False)
    return {"told": ["Your logo is removed from the reports."]}


async def _visitor(request: Request) -> Caller:
    """In the simulation a visitor asks as the manager of their own copy."""
    tenant = (await web._tenant(request))[1]
    if not tenant:
        raise HTTPException(401, web.ENDED)
    async with db.tx(tenant) as c:
        return (await people.managers(c))[0]


@router.post("/demo/report", dependencies=[Depends(ours)])
async def try_one(who: Caller = Depends(_visitor)) -> dict:
    await _begin(who)
    return {"ok": True}


@router.get("/demo/report")
async def how_far(request: Request, response: Response) -> dict:
    """The newest one of this copy, and what our code counted for it."""
    response.headers["Cache-Control"] = "no-store"
    if not (await web._tenant(request))[1]:
        return {"on": on(), "report": None}
    who = await _visitor(request)
    async with db.tx(who.tenant) as c:
        r = next(iter(await reports.recent(c, 1)), None)
    state: Literal["making", "ready", "failed"] | None = r and ("making" if r.state == "waiting" else r.state)
    return {"on": on(), "report": r and {"id": r.id, "state": state, "tries": r.tries, "writing": bool(r.turn), "week": r.figures["week"], "totals": r.figures["this_week"],
                                         "seconds": round((r.done_at - r.created_at).total_seconds()) if r.done_at else None}}


@router.get("/demo/report/{id}/pdf")
async def try_pdf(id: int, download: bool = False, who: Caller = Depends(_visitor)) -> Response:
    async with db.tx(who.tenant) as c:
        return _file(id, await reports.pdf(c, id), download)
