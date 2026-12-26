"""A new fault, told on a call by staff or a manager.

Two steps, held by the server and not by the agent: the first says what would be done and hands back a
slip for it; only that slip and a yes save it. The rules are the chat's own.
"""
import hashlib

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field

from agentkit import passes
from agentkit.identity import Caller
from agentkit.messages import Outbound
from agentkit.module import Ask, Ready
from agentkit.storage import db, outbox
from saathi.app import words
from saathi.app.phrases import WARNING
from saathi.app.voice import ACTS, NOT_NOW, Said, ours, pass_key, spoken
from saathi.modules import assets, people

ASKS = 5 * 60                    # how long a yes may take
REPORT = ACTS["complaints.report"]
router = APIRouter(prefix="/voice", dependencies=[Depends(ours)])


class Fault(Said):
    problem: str = Field("", max_length=200)
    vendor: str = Field("", max_length=80)       # only when asked which of them
    yes: str = Field("", max_length=100)          # "yes" once they have agreed to the question
    draft: str = Field("", max_length=2000)      # the slip from the first step


@router.post("/report")
async def report(said: Fault) -> dict:
    """Danger comes first: the warning is said, and the managers hear at once, whether or not it is saved."""
    reply = await _report(said)
    return reply | {"say": f"{WARNING} {reply['say']}"} if words.danger(said.problem) else reply


async def _report(said: Fault) -> dict:
    who = passes.read(pass_key(), said.token)
    if not who or who["r"] not in REPORT.roles:
        raise HTTPException(403, NOT_NOW)
    agreed = words.is_yes(said.yes) or said.yes.strip().lower() == "true"
    slip = passes.read(_slip_key(), said.draft) if agreed and said.draft else None
    if slip and (slip.get("t"), slip.get("i")) != (who["t"], who["i"]):
        slip = None
    async with db.tx(who["t"]) as c:
        me = await people.get(c, who["i"])
        if words.danger(said.problem):
            await _alarm(c, me, said.problem)
        data = slip["data"] if slip else {"words": said.machine, "said": "", "problem": said.problem}
        ready = await REPORT.prepare(c, me, data)
        if slip and said.machine and isinstance(ready, Ready) and _another(said.machine, ready.data["asset"], await assets.everything(c)):
            slip, data = None, {"words": said.machine, "said": "", "problem": said.problem or data["problem"]}       # "yes, but bike 1": asked again, about that one
            ready = await REPORT.prepare(c, me, data)
        if said.vendor and isinstance(ready, Ask) and ready.field == "vendor":
            chosen = await REPORT.read(c, me, data, "vendor", said.vendor)
            if chosen:
                data, ready = chosen, await REPORT.prepare(c, me, chosen)
        if not isinstance(ready, Ready):
            return {"done": False, "say": spoken(ready), "draft": ""}
        if not slip or slip["asked"] != _mark(ready.summary):       # not asked yet, or things have changed since
            token = passes.make(_slip_key(), ASKS, t=who["t"], i=who["i"], data=data, asked=_mark(ready.summary))
            return {"done": False, "say": ready.summary, "draft": token}
        out = await REPORT.apply(c, me, ready.data)
        await outbox.put(c, me.tenant, f"voice:{slip['asked']}:{said.draft[-24:]}", out)
        await db.log(c, me, REPORT.name, by="voice")
    return {"done": True, "say": next((o.text for o in out if o.to == me.address), "Done."), "draft": ""}


def _another(machine: str, asked: int, everything: list) -> bool:
    """Do they now name a thing that the question was not about?"""
    named = {a.id for a in assets.find(machine, everything)}
    return bool(named) and asked not in named


async def _alarm(c, me: Caller, problem: str) -> None:
    """Goes ahead of all other messages. Once only for the same words."""
    source = f"voice:danger:{me.tenant}:{me.id}:{_mark(problem)}"
    await c.execute("select pg_advisory_xact_lock(hashtext(%s))", (source,))
    if await db.one(c, "select 1 as sent from outbound where source = %s limit 1", source):
        return
    text = f"{me.name} spoke on a call about a possible danger: \"{problem}\". I asked them to stop using it and keep people away. Please check now."
    await outbox.put(c, me.tenant, source, [Outbound(m.address, text) for m in await people.managers(c) if m.id != me.id], urgent=True)


def _slip_key() -> str:
    return f"{pass_key()}:slip"           # a slip is never a pass, nor a pass a slip


def _mark(question: str) -> str:
    return hashlib.sha256(question.encode()).hexdigest()[:16]
