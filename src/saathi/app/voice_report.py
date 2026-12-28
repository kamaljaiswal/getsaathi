"""A new fault, told on a call by staff or a manager.

Two steps, held by the server and not by the agent: the first says what would be done and hands back a
slip for it; only that slip and a yes save it. The rules are the chat's own.
On a call "yes ... but bike 1" comes as two sentences, and the yes is acted on before the rest is heard. So what is
saved waits a little before anybody is told, and another machine named in that time takes it back.
"""
import hashlib
import re
import time

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field

from agentkit import passes
from agentkit.identity import Caller
from agentkit.messages import Outbound
from agentkit.module import Ask, Ready
from agentkit.storage import db, outbox
from saathi.app import peril, voice_ask, voice_visit, words
from saathi.app.voice import ACTS, NOT_NOW, Said, named, ours, pass_key, spoken, too_soon
from saathi.modules import assets, complaints, people

ASKS = 5 * 60                    # how long a yes may take
HOLD = 15                        # seconds before the others are told
TWICE = "1 minute"               # a yes heard again within this is the same yes
REPORT, CANCEL = ACTS["complaints.report"], ACTS["complaints.cancel"]
router = APIRouter(prefix="/voice", dependencies=[Depends(ours)])
router.include_router(voice_visit.router)
router.include_router(voice_ask.router)


class Fault(Said):
    problem: str = Field("", max_length=200)
    vendor: str = Field("", max_length=80)       # only when asked which of them
    yes: str = Field("", max_length=100)          # "yes" once they have agreed to the question
    draft: str = Field("", max_length=2000)      # the slip from the first step


@router.post("/report")
async def report(said: Fault) -> dict:
    """Danger comes first: the warning is said, and the managers hear at once, whether or not it is saved."""
    reply = await _report(said)
    return reply | {"say": f"{peril.warning(said.problem)} {reply['say']}"} if words.danger(said.problem) else reply


async def _report(said: Fault) -> dict:
    who = passes.read(pass_key(), said.token)
    if not who or who["r"] not in REPORT.roles:
        raise HTTPException(403, NOT_NOW)
    said = await named(said)
    agreed = words.is_yes(said.yes) or said.yes.strip().lower() == "true"
    asked = passes.read(_slip_key(), said.draft) if said.draft else None
    if asked and (asked.get("t"), asked.get("i")) != (who["t"], who["i"]):
        asked = None
    slip = asked if agreed else None
    async with db.tx(who["t"]) as c:
        me = await people.get(c, who["i"])
        if words.danger(said.problem):
            await _alarm(c, me, said.problem)
        data = slip["data"] if slip else {"words": said.machine, "said": "", "problem": said.problem} | ({"urgent": True} if complaints.urgent(said.problem) else {})
        await c.execute("select pg_advisory_xact_lock(hashtext(%s))", (f"voice:report:{me.tenant}:{me.id}",))      # two yeses may come at once
        last = await _last(c, me)
        if agreed and (say := await _again(c, me, said, slip, last)):
            return {"done": True, "say": say, "draft": ""}
        wrong = await _not_that_one(c, me, said, slip, last)
        if wrong:
            slip, data = None, {"words": said.machine, "said": "", "problem": said.problem, "instead_of": wrong}
        ready = await REPORT.prepare(c, me, data)
        if asked and not slip and not wrong and said.machine and isinstance(ready, Ask) and ready.field == "problem":       # only "but bike 1" was heard: the fault they have told already
            before = await REPORT.prepare(c, me, asked["data"])
            if isinstance(before, Ready):
                data = data | {"instead_of": {"asset": before.data["asset"], "problem": before.data["problem"]}}
                ready = await REPORT.prepare(c, me, data)
        if slip and said.machine and isinstance(ready, Ready) and _another(said.machine, ready.data["asset"], await assets.everything(c)):
            slip, data = None, {"words": said.machine, "said": "", "problem": said.problem or data["problem"]}       # "yes, but bike 1": asked again, about that one
            ready = await REPORT.prepare(c, me, data)
        if said.vendor and isinstance(ready, Ask) and ready.field == "vendor":
            chosen = await REPORT.read(c, me, data, "vendor", said.vendor)
            if chosen:
                data, ready = chosen, await REPORT.prepare(c, me, chosen)
        if not isinstance(ready, Ready):
            unknown = bool(said.machine) and not data.get("asset") and not assets.find(said.machine, await assets.everything(c))
            say = f"I do not find {said.machine}. {spoken(ready)}" if unknown and isinstance(ready, Ask) else spoken(ready)
            # the agent reads only these words: after a yes, or a name we do not know, it must hear that nothing is done
            return {"done": False, "say": _instead(wrong, f"Nothing is saved yet. {say}" if unknown or agreed else say), "draft": ""}
        if not slip or slip["asked"] != _mark(ready.summary) or too_soon(slip):       # not asked yet, or things have changed since
            token = passes.make(_slip_key(), ASKS, t=who["t"], i=who["i"], data=data, asked=_mark(ready.summary), at=time.time())
            return {"done": False, "say": _instead(wrong, _short(ready, await assets.everything(c))), "draft": token}
        out = await REPORT.apply(c, me, ready.data)
        source, new = f"voice:{slip['asked']}:{said.draft[-24:]}", ready.data["do"] == "report"
        await outbox.put(c, me.tenant, source, out, after=HOLD if new else 0)
        await db.log(c, me, REPORT.name, by="voice", **({"source": source, "complaint": out[0].about["complaint"]} if new else {}))
        silent = not new and any(x.id == ready.data["complaint"] and x.status == "open" for x in await complaints.open_on(c, ready.data["asset"]))
    say = next((o.text for o in out if o.to == me.address), "Done.") + (_no_vendor(me) if silent else "")
    if new and me.role not in voice_ask.ASK.roles and not ready.data["vendor"]:
        say += _no_vendor(me)
    return {"done": True, "say": _about(ready.data["name"], say) if new else say, "draft": ""}


def _no_vendor(me: Caller) -> str:
    """Staff may have asked for the vendor in the same breath: they must not hang up thinking that one was called."""
    return " No vendor has been told yet" + ("." if me.role in voice_ask.ASK.roles else ": only an admin can ask one.")


def _about(name: str, say: str) -> str:
    """The machine's name is said aloud, so a slip is heard while it can still be taken back."""
    return say.replace("Done.", f"Done. {name}:", 1)


async def _last(c, me: Caller) -> dict | None:
    """The newest fault they reported on a call; `just`: only now."""
    return await db.one(c, "select detail ->> 'source' as source, x.id, x.asset, x.problem, x.status, x.vendor, a.name, y.at > now() - %s::interval as just from activity y"
                           " join complaint x on x.id = (detail ->> 'complaint')::int join asset a on a.id = x.asset"
                           " where y.person = %s and y.kind = %s and detail ? 'source' and x.status <> 'cancelled' order by y.id desc limit 1", TWICE, me.id, REPORT.name)


async def _again(c, me: Caller, said: Fault, slip: dict | None, last: dict | None) -> str | None:
    """"Yes ... yes, tell them" comes as two. The second hears the same answer, not "You already reported this"."""
    if not last or not last["just"] or (slip and f":{slip['asked']}:" not in last["source"]):
        return None                                      # a yes to a newer question
    if said.problem and not complaints.same(said.problem, last["problem"]):
        return None
    if said.machine and last["asset"] not in {a.id for a in assets.find(said.machine, await assets.everything(c))}:
        return None
    told = await db.one(c, "select body ->> 'text' as text from outbound where source = %s and recipient = %s limit 1", last["source"], me.address)
    silent = last["status"] == "open" and not last["vendor"] and me.role not in voice_ask.ASK.roles
    return _about(last["name"], told["text"]) + (_no_vendor(me) if silent else "") if told else None


async def _not_that_one(c, me: Caller, said: Fault, slip: dict | None, last: dict | None) -> dict | None:
    """They name another machine right after a yes: what was saved is taken back, and nobody hears of it.
    Not if they tell of a different fault, or say yes to a newer question: that is a second report."""
    if not said.machine or not last or (slip and f":{slip['asked']}:" not in last["source"]) or not _another(said.machine, last["asset"], await assets.everything(c)):
        return None
    if said.problem and not complaints.same(said.problem, last["problem"]) or not await outbox.take_back(c, me.tenant, last["source"]):
        return None
    await CANCEL.apply(c, me, {"complaint": last["id"], "tell": False})        # its messages are not sent: nobody had heard of it
    await db.log(c, me, CANCEL.name, by="voice")
    return {"asset": last["asset"], "problem": last["problem"], "name": last["name"]}


def _short(ready: Ready, everything: list) -> str:
    """The question for the ear: without the tag, if the place is said, and without the last day of the paper.
    A "yes" said while the agent still speaks is not heard, so the question must not be long."""
    say, says = ready.summary, ready.data.get("says", "")
    there = next((assets.where(a, everything) for a in everything if a.id == ready.data.get("asset")), "")
    place = there.split(" Its ID is ")[0]
    if there and says:                   # the first question about a new fault
        say = say.replace(there, place, 1)
    return say.replace(says, re.sub(r"^(It is under .*?) until \d+ \w+( \d{4})?(?=[,.])", r"\1", says), 1) if says else say


def _instead(wrong: dict | None, say: str) -> str:
    return f"I have dropped {wrong['name']}. {say}" if wrong else say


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
    text = f"{me.name} spoke on a call about a possible danger: \"{problem}\". {peril.alarm(problem)} Please check now."
    await outbox.put(c, me.tenant, source, [Outbound(m.address, text) for m in await people.managers(c) if m.id != me.id], urgent=True)


def _slip_key() -> str:
    return f"{pass_key()}:slip"           # a slip is never a pass, nor a pass a slip


def _mark(question: str) -> str:
    return hashlib.sha256(question.encode()).hexdigest()[:16]
