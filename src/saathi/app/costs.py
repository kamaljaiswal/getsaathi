"""The admin records what a thing cost and what its papers cost, and adds the photo of the bill."""
import asyncio
import uuid
from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from agentkit import photos
from agentkit.identity import Caller
from agentkit.storage import db, files
from saathi.app.signin import here, ours
from saathi.modules import assets, cover

router = APIRouter(prefix="/api")
MOST = Decimal(10) ** 9


class Purchase(BaseModel):
    bought: date | None = None
    price: Decimal | None = Field(None, ge=0, le=MOST, decimal_places=2)
    seller: str = Field("", max_length=80)
    invoice: str = Field("", max_length=40)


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
        return await _done(c, who, await assets.buy(c, id, given.bought, given.price, " ".join(given.seller.split()) or None,
                                                    " ".join(given.invoice.split()) or None), "purchase")


@router.post("/contracts/{id}/cost", dependencies=[Depends(ours)])
async def paper_cost(id: int, given: Cost, who: Caller = Depends(admin)) -> dict:
    async with db.tx(who.tenant) as c:
        return await _done(c, who, await cover.pay(c, id, given.cost), "cover")


@router.post("/assets/{id}/invoice", dependencies=[Depends(ours)])
async def invoice_photo(id: int, request: Request, who: Caller = Depends(admin)) -> dict:
    """The photo itself is the body. We keep a clean copy, never the file as it came."""
    raw = bytearray()
    async for piece in request.stream():
        raw += piece
        if len(raw) > photos.BIGGEST:
            raise HTTPException(413, "This photo is too big.")
    try:
        photo = await asyncio.to_thread(photos.clean, bytes(raw))
    except photos.NoPhoto:
        raise HTTPException(422, "I could not open this photo. Please choose a JPEG or PNG.") from None
    async with db.tx(who.tenant) as c:
        if await files.lately(c) >= 30:
            raise HTTPException(429, "That is enough photos for one day.")
        file = await files.keep(c, who.tenant, f"bill-{uuid.uuid4().hex}", photo)
        return await _done(c, who, await assets.bill(c, id, file), "bill")
