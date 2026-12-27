"""What Saathi says without being asked. A module may have lines for it; the most pressing one becomes a question that waits for a yes."""
import logging
from dataclasses import replace
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from agentkit import drafts
from agentkit.identity import Caller
from agentkit.messages import Outbound
from agentkit.storage import db, outbox
from saathi.app import servicing
from saathi.modules import complaints, cover, people, upkeep

HOURS = range(9, 19)             # nobody is disturbed early or late
AFTER = timedelta(hours=6)     # a day has at least this much daytime left when the reminder goes
STILL = "This is still waiting for your answer:"
log = logging.getLogger("saathi")


async def ask(c, only: Caller | None = None) -> list[Outbound]:
    """One question, for each manager who has none open. The first yes counts for all. `only`: they are writing to us just now."""
    out = []
    for line in (await cover.due(c, retry_now=only is not None))[:1]:
        turn = only.turn if only else f"morning:{line.data['contract']}:{line.data['step']}:{await db.today(c)}"
        for whom in [only] if only else await people.managers(c):
            free = await drafts.expire(c, whom)
            out += free
            if await drafts.current(c, whom):
                continue
            asked = await drafts.ask(c, replace(whom, turn=turn), whom, line.action, line.data)
            out += [replace(o, about={**o.about, "renewal": line.data["contract"], "step": line.data["step"]}) for o in asked]
            if asked:
                await cover.was_asked(c, whom, line.data)
    return out


async def waiting(c) -> list[Outbound]:
    """Somebody is waiting for an answer. Remind whoever has it, once; after a day it lapses and the one waiting is told."""
    out = []
    for row in await db.rows(c, "select distinct who from draft where state in ('open', 'queued') and data ? 'awaited'"
                                " and created_at < now() - %s", AFTER):
        whom = await people.get(c, int(row["who"].split(":")[1]))
        opened = await drafts.expire(c, whom)
        draft = await drafts.current(c, whom)
        if not whom.address:
            continue
        out += opened
        if not draft or not draft.data.get("awaited") or draft.data.get("reminded") or not hasattr(drafts.ACTIONS[draft.action], "lapsed"):
            continue
        if await db.one(c, "update draft set data = data || '{\"reminded\": true}' where id = %s and created_at < now() - %s returning id", draft.id, AFTER):
            out += [] if opened else [Outbound(whom.address, STILL), drafts.show(draft, whom.address)]
    return out


async def one_place(tenant: int) -> int:
    """How many messages it put in the queue."""
    async with db.tx(tenant) as c:
        out = await waiting(c) + await servicing.remind(c) + await complaints.chase(c) + await ask(c)       # a question stays last
        await outbox.put(c, tenant, f"morning:{tenant}:{await db.today(c)}", out)
    return len(out)


async def every_place(now: datetime | None = None) -> None:
    """Every few minutes, for every real place where it is daytime. In the simulation a button does it."""
    async with db.tx() as c:
        places = await db.rows(c, "select id, timezone from tenants() where visitor is null and not expired")
    for p in places:
        if (now or datetime.now(ZoneInfo(p["timezone"]))).hour not in HOURS:
            continue
        try:
            await one_place(p["id"])
        except Exception:                                # one place must not stop the others
            log.exception("the morning round failed for a place")


async def while_here(me: Caller) -> list[Outbound]:
    """A reminder or a question that could not reach them, now that they write to us."""
    if me.role != "manager":
        return []
    async with db.tx(me.tenant) as c:
        out = await servicing.remind(c, me)
        return out + (await ask(c, me) if await cover.missed(c) and not await drafts.current(c, me) else [])


async def lost(c, message: Outbound, certain: bool) -> list[Outbound]:
    """A message did not arrive. Who must hear of it?"""
    if "service" in message.about:
        if certain:                                      # what may have arrived is not said twice
            await upkeep.not_told(c, message.about["service"])
        return []
    return await (cover if "renewal" in message.about else complaints).not_told(c, message, certain)
