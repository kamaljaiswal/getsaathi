"""An admin asks a vendor, on a call, to repair what is already reported.

Two steps, held by the server and not by the agent: the first says who would get which words and hands back a
slip for it; only that slip and a yes send them. The rules are the chat's own.
"""
import asyncio
import hashlib
import time

from fastapi import APIRouter, HTTPException
from pydantic import Field

from agentkit import passes
from agentkit.module import Ask, Ready
from agentkit.storage import db, outbox
from saathi.app import words
from saathi.app.names import in_english
from saathi.app.voice import ACTS, NOT_NOW, Said, named, pass_key, spoken, too_soon
from saathi.modules import assets, complaints, people, vendors

ASKS = 5 * 60                    # how long a yes may take
ASK = ACTS["complaints.ask"]
router = APIRouter()             # joins the voice tools, behind their key


class Wish(Said):
    vendor: str = Field("", max_length=80)       # only if they named one
    note: str = Field("", max_length=200)        # what else the vendor should hear
    yes: str = Field("", max_length=100)         # "yes" once they have agreed to the question
    draft: str = Field("", max_length=3000)      # the slip from the first step


@router.post("/ask_vendor")
async def ask_vendor(said: Wish) -> dict:
    who = passes.read(pass_key(), said.token)
    if not who or who["r"] == "vendor":
        raise HTTPException(403, NOT_NOW)
    said, vendor = await asyncio.gather(named(said), in_english(said.vendor))
    vendor = "" if complaints.names_nobody(vendor) else vendor.strip()            # "the AMC vendor": whoever had it
    agreed = words.is_yes(said.yes) or said.yes.strip().lower() == "true"
    slip = passes.read(_slip_key(), said.draft) if said.draft else None
    if slip and (slip["t"], slip["i"]) != (who["t"], who["i"]):
        slip = None
    async with db.tx(who["t"]) as c:
        me = await people.get(c, who["i"])
        if me.role not in ASK.roles:
            return _not_yet("Only an admin can ask a vendor. No vendor was told.")
        await c.execute("select pg_advisory_xact_lock(hashtext(%s))", (f"voice:ask:{me.tenant}:{me.id}",))        # two yeses may come at once
        meant = {a.id for a in assets.find(said.machine, await assets.everything(c))} if said.machine else set()
        firm = vendors.named(vendor, await vendors.everyone(c)) if vendor else None
        # their yes is for what was asked, unless they now name another thing or vendor, or add something
        same = agreed and slip and (not said.machine or slip["data"]["asset"] in meant) and (
            not vendor or firm and firm.id == slip["data"]["firm"]) and said.note.strip() in ("", slip["data"].get("note"))
        source = f"voice:ask:{said.draft[-24:]}"
        if same and (before := await db.one(c, "select body ->> 'text' as text from outbound where source = %s and recipient = %s limit 1", source, me.address)):
            return _done(slip["data"]["name"], before["text"], said.draft)                    # "yes ... yes, send it": sent once, answered the same
        data = slip["data"] if same else {"words": said.machine, "vendor": vendor, "note": said.note.strip()}
        if slip and not same and not said.machine:                               # "no, CoolCare": still about the same thing
            data |= {"asset": slip["data"]["asset"], "note": data["note"] or slip["data"].get("note", "")}
        ready = await ASK.prepare(c, me, data)
        if not isinstance(ready, Ready):
            unknown = said.machine if said.machine and not meant else vendor if vendor and not firm else ""
            say = f"{spoken(ready)} {', '.join([*ready.quick[:-2], ' or '.join(ready.quick[-2:])])}?" if isinstance(ready, Ask) and ready.quick else spoken(ready)
            return _not_yet(f"No vendor was told yet. {f'I do not find {unknown}. ' if unknown else ''}{say}")
        mark = hashlib.sha256(ready.summary.encode()).hexdigest()[:16]
        name = (await assets.get(c, ready.data["asset"])).name
        if not same or slip["asked"] != mark or too_soon(slip):      # not asked yet, or things have changed since
            keep = {k: ready.data[k] for k in ("asset", "firm", "note") if ready.data.get(k)} | {"name": name}
            token = passes.make(_slip_key(), ASKS, t=who["t"], i=who["i"], data=keep, asked=mark, at=time.time())
            missed = f"I do not find {said.machine}. " if said.machine and not meant else ""
            return {"done": False, "say": missed + ready.data["short"], "draft": token}
        out = await ASK.apply(c, me, ready.data)
        await outbox.put(c, me.tenant, source, out)
        await db.log(c, me, ASK.name, by="voice", complaint=ready.data["complaint"])
    return _done(name, next(o.text for o in out if o.to == me.address), said.draft)


def _done(name: str, say: str, slip: str) -> dict:
    """The slip is given back, so a yes heard twice finds what it did and sends nothing more."""
    return {"done": True, "say": say.replace("Done.", f"Done. {name}:", 1), "draft": slip}


def _not_yet(say: str) -> dict:
    return {"done": False, "say": say, "draft": ""}


def _slip_key() -> str:
    return f"{pass_key()}:ask"            # its own, so no other slip or pass stands in for it
