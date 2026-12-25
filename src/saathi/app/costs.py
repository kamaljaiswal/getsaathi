"""The admin records what a thing cost and what its papers cost, and adds the photo of the bill."""
import asyncio
import logging
import time
import uuid
from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from agentkit import photos
from agentkit.identity import Caller
from agentkit.sarvam import flow
from agentkit.sarvam.documents import Unreadable
from agentkit.storage import db, files
from saathi.app import bills
from saathi.app.settings import settings
from saathi.app.signin import here, ours
from saathi.modules import assets, cover

router = APIRouter(prefix="/api")
MOST = Decimal(10) ** 9
A_DAY, MADE_UP_A_DAY = 30, 3      # files for each place; reading costs money, and anybody can make a made-up place
log = logging.getLogger("saathi")
MADE_UP_READS = 40               # bills read in a day for all made-up places together: anybody can start another one
_read: list[float] = []          # when; one process serves the app


def _room_for_a_visitor() -> bool:
    _read[:] = [t for t in _read if time.monotonic() - t < 86400]
    if len(_read) >= MADE_UP_READS:
        return False
    _read.append(time.monotonic())
    return True


class Purchase(BaseModel):
    bought: date | None = None
    price: Decimal | None = Field(None, ge=0, le=MOST, decimal_places=2)
    seller: str = Field("", max_length=80)
    invoice: str = Field("", max_length=40)
    model: str = Field("", max_length=60)
    serial: str = Field("", max_length=60)


class Cost(BaseModel):
    cost: Decimal | None = Field(None, ge=0, le=MOST, decimal_places=2)


def admin(signed=Depends(here)) -> Caller:
    if signed[0].role != "manager":
        raise HTTPException(403, "Only an admin can do this.")
    return signed[0]


async def _done(c, who: Caller, found: bool, what: str) -> dict:
    if not found:
        raise HTTPException(404, "This one is not here.")
    await db.log(c, who, "money", saved=what)                # that it was saved, never how much
    return {"told": ["Saved."]}


@router.post("/assets/{id}/purchase", dependencies=[Depends(ours)])
async def purchase(id: int, given: Purchase, who: Caller = Depends(admin)) -> dict:
    async with db.tx(who.tenant) as c:
        if given.bought and given.bought > await db.today(c):
            raise HTTPException(422, "The purchase date cannot be in the future.")
        words = [" ".join(x.split()) or None for x in (given.seller, given.invoice, given.model, given.serial)]
        return await _done(c, who, await assets.buy(c, id, given.bought, given.price, *words), "purchase")


@router.post("/contracts/{id}/cost", dependencies=[Depends(ours)])
async def paper_cost(id: int, given: Cost, who: Caller = Depends(admin)) -> dict:
    async with db.tx(who.tenant) as c:
        return await _done(c, who, await cover.pay(c, id, given.cost), "cover")


async def _file(request: Request) -> tuple[str, str, bytes]:
    """(name, kind, bytes) of what was sent: a PDF as it is, a photo as a clean copy, never as it came."""
    raw = bytearray()
    async for piece in request.stream():
        raw += piece
        if len(raw) > photos.BIGGEST:
            raise HTTPException(413, "This file is too big.")
    if raw.startswith(b"%PDF-"):
        return "bill.pdf", "application/pdf", bytes(raw)
    try:
        return "bill.jpg", "image/jpeg", await asyncio.to_thread(photos.clean, bytes(raw))
    except photos.NoPhoto:
        raise HTTPException(422, "I could not open this. Please choose a PDF, a JPEG or a PNG.") from None


@router.post("/assets/{id}/invoice", dependencies=[Depends(ours)])
async def bill(id: int, request: Request, who: Caller = Depends(admin)) -> dict:
    """The file itself is the body. It is kept with the thing, and read if a workflow is set."""
    name, kind, raw = await _file(request)
    async with db.tx(who.tenant) as c:
        if not any(a.id == id for a in await assets.everything(c)):
            raise HTTPException(404, "This one is not here.")
        await c.execute("select pg_advisory_xact_lock(hashtext(%s))", (f"files:{who.tenant}",))     # so two at once cannot pass the count
        made_up = (await db.one(c, "select visitor is not null as v from tenant where id = %s", who.tenant))["v"]
        if await files.lately(c) >= (MADE_UP_A_DAY if made_up else A_DAY):
            raise HTTPException(429, "That is enough files for one day.")
        await assets.bill(c, id, await files.keep(c, who.tenant, f"bill-{uuid.uuid4().hex}", raw))
        await db.log(c, who, "money", saved="bill")
    cfg = settings()
    if not cfg.bill_flow or not cfg.has_sarvam_key or (made_up and not _room_for_a_visitor()):
        return {"told": ["Kept. Please enter the details below."], "read": {}}
    try:
        data = await flow.read(cfg.bill_flow, cfg.bill_flow_environment, name, raw, kind)
    except Unreadable as e:
        log.warning("a bill was not read: %s", e)
        return {"told": ["I kept the bill but could not read it now. Please enter the details below."], "read": {}}
    found, note = bills.suggest(data)
    return {"told": [note], "read": found}
