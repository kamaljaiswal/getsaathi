"""Asset checks in the panel. An admin starts and finishes one; anybody signed in says what they found.

Something damaged goes into the usual repair report, with its usual yes. The record changes only when an admin says so."""
import csv
import io
import uuid
from collections import Counter
from dataclasses import replace
from typing import Literal

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field

from agentkit import drafts
from agentkit.identity import Caller
from agentkit.messages import Inbound
from agentkit.storage import db
from saathi.app import words
from saathi.app.home import question
from saathi.app.panel import FIRST
from saathi.app.repairs import zone
from saathi.app.signin import here, ours
from saathi.modules import assets, checks, people

router = APIRouter(prefix="/api")
NOT_HERE = "This one is not here."
OVER = "This check is finished, or an admin has put this one right already."
SAYS = {"here": "Here", "moved": "Moved", "missing": "Not found", "damaged": "Damaged", None: "Not checked"}
SETTLED = {"moved": "Record updated", "missing": "Found again"}


class Scope(BaseModel):
    place: str | None = Field(None, max_length=80)
    category: str | None = Field(None, max_length=40)


class Seen(BaseModel):
    found: Literal["here", "moved", "missing", "damaged"]
    note: str = Field("", max_length=200)


class About(BaseModel):
    name: str = Field(max_length=80)
    place: str = Field("", max_length=80)
    category: str = Field("", max_length=40)
    keeper: int | None = None


def person(signed=Depends(here)) -> Caller:
    return signed[0]


def admin(who: Caller = Depends(person)) -> Caller:
    if who.role != "manager":
        raise HTTPException(403, "Only an admin can do this.")
    return who


def plain(typed: str, what: str, least: int = 0) -> str:
    """One line that may go into a message."""
    text = " ".join(typed.split())
    if len(text) < least or any(ch in text for ch in '"<>{}[]'):
        raise HTTPException(422, f"Please write {what} without quotes or brackets." if text else f"Please write {what}.")
    return text


def scope(r: checks.Round) -> str:
    return " and ".join(x for x in (r.category, r.place) if x) or "Everything"


async def _round(c, me: Caller, r: checks.Round) -> dict:
    where, who = await zone(c, me), {p.id: p.name for p in await people.everyone(c)}
    when = lambda t: f"{t.astimezone(where):%-d %b %Y, %-I:%M %p}" if t else ""  # noqa: E731
    name = lambda id: who.get(id, "Somebody who has left") if id else ""  # noqa: E731
    found = await checks.lines(c, r.id)
    return {"id": r.id, "scope": scope(r), "started": when(r.started_at), "by": name(r.started_by), "ended": when(r.ended_at),
            "counts": {k or "waiting": n for k, n in Counter(x.found for x in found).items()}, "total": len(found),
            "lines": [{"asset": x.asset, "tag": x.tag, "name": x.name, "place": x.place or "", "category": x.category or "", "keeper": x.keeper or "",
                       "found": x.found, "says": SAYS[x.found], "note": x.note or "", "by": name(x.seen_by), "at": when(x.seen_at),
                       "settled": SETTLED[x.found] if x.settled_at else ""} for x in found]}


@router.get("/checks")
async def page(response: Response, who: Caller = Depends(person)) -> dict:
    response.headers["Cache-Control"] = "no-store"
    async with db.tx(who.tenant) as c:
        now, boss = await checks.running(c), who.role == "manager"
        everything, kept = await assets.everything(c), await assets.profiles(c)
        return {"now": await _round(c, who, now) if now else None,
                "before": [await _round(c, who, r) for r in await checks.recent(c)] if boss else [],
                "places": sorted({a.place for a in everything if a.place}), "categories": sorted({p.category for p in kept.values() if p.category}),
                "question": await question(c, who)}


@router.post("/checks", dependencies=[Depends(ours)])
async def begin(wanted: Scope, who: Caller = Depends(admin)) -> dict:
    try:
        async with db.tx(who.tenant) as c:
            id = await checks.begin(c, who, wanted.place or None, wanted.category or None)
            if not id:
                raise HTTPException(422, "Nothing on record fits that.")
            await db.log(c, who, "check", started=id)
    except psycopg.errors.UniqueViolation:
        raise HTTPException(409, "A check is open already. Please finish it first.") from None
    return {"told": ["The check has started. Everyone who signs in here can now say what they find."]}


@router.post("/checks/{id}/lines/{asset}", dependencies=[Depends(ours)])
async def mark(id: int, asset: int, seen: Seen, request: Request, who: Caller = Depends(person)) -> dict:
    asks = {"moved": "where it is now", "damaged": "what is wrong"}.get(seen.found)
    note = plain(seen.note, asks, 2) if asks else None
    who = replace(who, turn=f"panel-{uuid.uuid4().hex}", said=note or "", language="en")
    if seen.found == "damaged" and words.danger(note):
        await request.app.state.talk.warn(who, Inbound(who.turn, who.address, "text", note))
    async with db.tx(who.tenant) as c:
        if not await checks.line(c, id, asset):
            raise HTTPException(404, NOT_HERE)
        if asset in await assets.left(c):
            raise HTTPException(409, "This one has been retired since the check began.")
        if seen.found == "damaged" and await drafts.current(c, who):
            raise HTTPException(409, FIRST)
        if not await checks.mark(c, who, id, asset, seen.found, note):
            raise HTTPException(409, OVER)
        if seen.found == "damaged":
            await drafts.start(c, who, "complaints.report", {"asset": asset, "problem": note, "part": "", "said": note, "told": True})
        await db.log(c, who, "check", round=id, asset=asset, found=seen.found)
    return {"told": ["Noted as damaged. To report it for repair, please answer the question on this page."] if seen.found == "damaged" else []}


@router.post("/checks/{id}/lines/{asset}/settle", dependencies=[Depends(ours)])
async def settle(id: int, asset: int, who: Caller = Depends(admin)) -> dict:
    """Moved: the record gets the new place. Not found: it has turned up."""
    async with db.tx(who.tenant) as c:
        x = await checks.line(c, id, asset)
        if not x:
            raise HTTPException(404, NOT_HERE)
        if not await checks.settle(c, who, id, asset):
            raise HTTPException(409, "There is nothing left to put right here.")
        if x.found == "moved":
            await assets.move(c, asset, x.note)
        await db.log(c, who, "check", round=id, asset=asset, settled=x.found)
    return {"told": [f"{x.name} is now on record as: {x.note}." if x.found == "moved" else f"{x.name} is noted as found again."]}


@router.post("/checks/{id}/end", dependencies=[Depends(ours)])
async def end(id: int, who: Caller = Depends(admin)) -> dict:
    async with db.tx(who.tenant) as c:
        if not await checks.end(c, id):
            raise HTTPException(409, "This check is finished already.")
        await db.log(c, who, "check", ended=id)
    return {"told": ["The check is finished. Its result is kept below."]}


def _cell(text: str) -> str:
    """A spreadsheet must show what somebody typed, never run it."""
    return f"'{text}" if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


@router.get("/checks/{id}/csv")
async def as_csv(id: int, who: Caller = Depends(admin)) -> Response:
    async with db.tx(who.tenant) as c:
        r = await checks.get(c, id)
        if not r:
            raise HTTPException(404, NOT_HERE)
        got = await _round(c, who, r)
    out = io.StringIO()
    table = csv.writer(out)
    table.writerow(["Tag", "Asset", "Category", "Keeper", "Place on record", "Result", "Note", "Checked by", "Checked at", "Put right"])
    for x in got["lines"]:
        table.writerow([_cell(x[k]) for k in ("tag", "name", "category", "keeper", "place", "says", "note", "by", "at", "settled")])
    return Response("\ufeff" + out.getvalue(), media_type="text/csv; charset=utf-8", headers={
        "Content-Disposition": f'attachment; filename="asset-check-{id}.csv"', "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})


@router.post("/assets/{id}/about", dependencies=[Depends(ours)])
async def about(id: int, given: About, who: Caller = Depends(admin)) -> dict:
    """The admin corrects what is on record. The tag stays: it may be on a label."""
    name, place, category = plain(given.name, "a name", 2), plain(given.place, "a place"), plain(given.category, "a category")
    async with db.tx(who.tenant) as c:
        if given.keeper is not None and given.keeper not in {p.id for p in await people.everyone(c)}:
            raise HTTPException(422, "Please choose a keeper from the list.")
        if not await assets.describe(c, id, name, place or None, category or None, given.keeper):
            raise HTTPException(404, NOT_HERE)
        await db.log(c, who, "asset", changed=id)
    return {"told": ["Saved."]}
