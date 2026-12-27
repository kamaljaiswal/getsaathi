"""A vendor was asked for a day and has given none. They are reminded once; then the managers hear of it, and may ask somebody else."""
from collections import defaultdict
from dataclasses import replace
from datetime import datetime, timedelta

from agentkit import drafts
from agentkit.messages import Outbound
from agentkit.storage import db, inbox
from saathi.modules import assets, cover, people, vendors
from saathi.modules.complaints import queries, rules

WAIT = timedelta(hours=4)        # after we asked, after the reminder, or after they last wrote
WAIT_URGENT = timedelta(hours=1)


async def chase(c, ahead: timedelta = timedelta()) -> list[Outbound]:
    """Called every few minutes in the daytime. `ahead`: as if so much time had passed, for the simulation."""
    now = (await db.one(c, "select now() as t"))["t"] + ahead
    place, quiet, out = await queries.place(c), defaultdict(list), []
    for x in await queries.no_day_yet(c):
        vendor = await vendors.get(c, x.vendor) if x.vendor else None
        if not vendor or not vendor.messages_ok or not vendor.address or not x.told_at:
            continue                                     # nobody we wrote to
        if now - await _since(c, x, vendor) >= (WAIT_URGENT if x.urgent else WAIT):
            quiet[vendor.id, x.nudged_at is not None].append((x, vendor))
    for (_, reminded), found in quiet.items():
        out += await _tell(c, found) if reminded else [await _nudge(c, place, found)]
    return out


async def _since(c, x: queries.Complaint, vendor) -> datetime:
    """When the silence began."""
    return max(t for t in (x.told_at, x.nudged_at, await inbox.last_word(c, vendor.address)) if t)


async def _nudge(c, place: str, found: list) -> Outbound:
    """One message, however many repairs wait for them."""
    vendor = found[0][1]
    for x, _ in found:
        await queries.nudged(c, x.id)
    if len(found) == 1:
        x = found[0][0]
        text = rules.to_vendor(vendor.name, place, await _machine(c, x), x.problem, again=True, urgent=x.urgent)
    else:
        lines = [f"- {(await _machine(c, x)).rstrip(',')}: {x.problem}{'. It is urgent' if x.urgent else ''}" for x, _ in found]
        text = "\n".join([f"{rules.hello(vendor.name, place)} These still need a repair:", *lines, "Which day can you come?"])
    return Outbound(vendor.address, text, about={"complaint": found[-1][0].id, "request": True})


async def _tell(c, found: list) -> list[Outbound]:
    """The managers decide. Somebody who knows the thing is offered, and gets nothing before a yes."""
    out, bosses = [], [m for m in await people.managers(c) if m.address]
    for x, vendor in found if bosses else []:
        await queries.silent(c, x.id)
        name, about = (await assets.get(c, x.asset)).name, {"complaint": x.id}
        other = await _other(c, x)
        said = f"{vendor.name} has given no day for {name} ({x.problem}). I have reminded them once."
        if x.covered:
            said += f" {name} is under their warranty or AMC, so a call to them may save money."
        if not other:
            firms = [v.name for v in await _reachable(c, x)][:2]
            said += f" Please call them, or name another vendor, such as {' or '.join(firms)}, and I will ask them." if firms else " Please call them."
        for m in bosses:
            out.append(Outbound(m.address, said, about=about))
            if other:
                asks = replace(m, turn=f"silent:{x.id}:{x.told_at.isoformat()}")
                out += await drafts.ask(c, asks, m, "complaints.ask", {"asset": x.asset, "complaint": x.id, "firm": other.id, "as": queries.stamp(x)})
    return out


async def _reachable(c, x: queries.Complaint) -> list:
    return [v for v in await vendors.everyone(c) if v.id != x.vendor and v.messages_ok and v.address]


async def _other(c, x: queries.Complaint):
    """Whoever else repaired this very thing last, or covered it."""
    firms = {v.id: v for v in await _reachable(c, x)}
    knew = [*await queries.repaired_by(c, x.asset), *(k.vendor for k in await cover.papers(c, x.asset))]
    return next((firms[v] for v in knew if v in firms), None)


async def _machine(c, x: queries.Complaint) -> str:
    asset = await assets.get(c, x.asset)
    return f"{asset.name}, {asset.place}," if asset.place else asset.name
