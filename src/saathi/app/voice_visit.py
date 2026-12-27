"""A vendor's day for a visit, told on a call.

Two steps, held by the server and not by the agent: the first works out the day and hour and hands back the
question with a slip for it; only that slip and a yes save it. The rules are the chat's own.
"""
import hashlib
import time

from fastapi import APIRouter
from pydantic import Field

from agentkit import passes
from agentkit.module import Ready
from agentkit.storage import db
from saathi.app import words
from saathi.app.voice import ACTS, Said, _send, _vendor, _who, named, pass_key, spoken, too_soon
from saathi.modules import complaints

ASKS = 5 * 60                    # how long a yes may take
VISIT = ACTS["complaints.visit"]
router = APIRouter()             # joins the voice tools, behind their key


class Day(Said):
    day: str = Field("", max_length=40)
    at: str = Field("", max_length=20)
    yes: str = Field("", max_length=100)         # "yes" once they have agreed to the question
    draft: str = Field("", max_length=2000)      # the slip from the first step


@router.post("/visit_day")
async def visit_day(said: Day) -> dict:
    who = _who(said)
    said = await named(said)
    agreed = words.is_yes(said.yes) or said.yes.strip().lower() == "true"
    slip = passes.read(_slip_key(), said.draft) if said.draft else None
    if slip and (slip["t"], slip["i"]) != (who["t"], who["i"]):
        slip = None
    async with db.tx(who["t"]) as c:
        day = complaints.find_day(said.day, await db.today(c))
        hour = f"{said.at} baje" if said.at.strip().isdecimal() else said.at      # "4" alone, in the field for the hour
        at = complaints.find_time(f"{said.day} {hour}") or complaints.find_time(hour)      # "tomorrow at 4 pm" may come as the day
        new = ({"day": day.isoformat()} if day else {}) | ({"at": at.isoformat()} if at else {})
        me, job = await _vendor(c, said, who)
        # their yes is for what was asked, unless this call names another day, hour or thing
        same = agreed and slip and all(slip["data"].get(k) == v for k, v in new.items()) and (
            not said.machine or isinstance(job, dict) and job["complaint"] == slip["data"]["complaint"])
        if same:
            data = slip["data"]
        elif not day:
            return {"done": False, "say": "Which day can you come?", "draft": ""}
        elif isinstance(job, str):
            return {"done": False, "say": job, "draft": ""}
        else:
            data = {"said": said.day} | new | job
        ready = await VISIT.prepare(c, me, data)                 # the date and hour are worked out here, never by the agent
        if not isinstance(ready, Ready):
            return {"done": False, "say": spoken(ready), "draft": ""}
        mark = hashlib.sha256(ready.summary.encode()).hexdigest()[:16]
        if not same or slip["asked"] != mark or too_soon(slip):                    # not asked yet, or things have changed since
            token = passes.make(_slip_key(), ASKS, t=who["t"], i=who["i"], data=ready.data, asked=mark, at=time.time())
            return {"done": False, "say": ready.summary, "draft": token}
        await _send(c, me, await VISIT.apply(c, me, ready.data))
        await db.log(c, me, VISIT.name, by="voice", complaint=ready.data["complaint"])
    return {"done": True, "say": "Thank you. I have told them.", "draft": ""}


def _slip_key() -> str:
    return f"{pass_key()}:visit"          # its own, so no other slip or pass stands in for it
