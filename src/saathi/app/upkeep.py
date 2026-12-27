"""The admin sets how often a thing is serviced, and writes down that it was done."""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from agentkit.identity import Caller
from agentkit.storage import db
from saathi.app.costs import admin
from saathi.app.repairs import day
from saathi.app.signin import ours
from saathi.modules import assets, upkeep

router = APIRouter(prefix="/api")


class Schedule(BaseModel):
    every: int | None = Field(None, ge=1, le=60)     # months; empty: stop
    due: date | None = None                          # empty: that many months from today


class Done(BaseModel):
    on: date | None = None                           # empty: today


async def _here(c, id: int) -> None:
    if not any(a.id == id for a in await assets.everything(c)):
        raise HTTPException(404, "This one is not here.")


def _said(d: date) -> str:
    return f"{day(d)} {d.year}"


@router.post("/assets/{id}/service", dependencies=[Depends(ours)])
async def schedule(id: int, given: Schedule, who: Caller = Depends(admin)) -> dict:
    async with db.tx(who.tenant) as c:
        await _here(c, id)
        today = await db.today(c)
        due = None if given.every is None else given.due or upkeep.after(today, given.every)
        now = await upkeep.plan(c, id)
        kept = now and due == now.due                    # an overdue date left as it was
        if due and not kept and not today <= due <= upkeep.after(today, 120):
            raise HTTPException(422, "The next service date must be today or later, within ten years.")
        await upkeep.schedule(c, who, id, given.every, due)
        await db.log(c, who, "service", asset=id, every=given.every)
    return {"told": [f"Saved. The next service is due on {_said(due)}." if due else "The regular service is stopped."]}


@router.post("/assets/{id}/service/done", dependencies=[Depends(ours)])
async def serviced(id: int, given: Done, who: Caller = Depends(admin)) -> dict:
    async with db.tx(who.tenant) as c:
        await _here(c, id)
        today = await db.today(c)
        on = given.on or today
        if not upkeep.after(today, -120) <= on <= today:
            raise HTTPException(422, "The service date cannot be in the future.")
        due = await upkeep.done(c, who, id, on)
        if not due:
            raise HTTPException(409, "There is no service schedule for this one.")
        await db.log(c, who, "service", asset=id, done=on.isoformat())
    return {"told": [f"Written down. The next service is due on {_said(due)}."]}
