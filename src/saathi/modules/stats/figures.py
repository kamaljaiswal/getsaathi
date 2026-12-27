"""What is counted, and the life of one thing. Only of what is on record."""
from collections import Counter
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from zoneinfo import ZoneInfo

from agentkit.identity import Caller
from agentkit.storage import db
from saathi.modules import assets, checks, complaints, cover, people, vendors, upkeep

ALL = 1_000_000                  # no limit: what is counted is counted whole


@dataclass(frozen=True)
class Repair:
    asset: int
    name: str
    problem: str
    vendor: str | None
    status: str
    reported: date
    closed: date | None
    amount: Decimal | None


@dataclass(frozen=True)
class Thing:
    id: int
    tag: str
    name: str
    place: str
    category: str
    keeper: str
    covered: bool
    amc: bool                    # in force today, and so for the warranty
    warranty: bool
    ended: bool                  # it had a warranty or an AMC, and that is over
    broken: bool
    cost: dict | None            # for managers only
    bought: date | None          # everybody may see the day, only managers the price


@dataclass(frozen=True)
class Event:
    on: date
    what: str
    amount: Decimal | None = None      # for managers only
    tone: str = "grey"


async def zone(c, me: Caller) -> ZoneInfo:
    return ZoneInfo((await db.one(c, "select timezone from tenant where id = %s", me.tenant))["timezone"])


async def repairs(c, me: Caller, asset: int | None = None) -> list[Repair]:
    """Newest first, without the cancelled ones. A manager sees all, others what they reported."""
    here, firms = await zone(c, me), {v.id: v.name for v in await vendors.everyone(c)}
    names = {a.id: a.name for a in await assets.everything(c, retired=True)}
    return [Repair(x.asset, names[x.asset], x.problem, firms.get(x.vendor), x.status, x.created_at.astimezone(here).date(),
                   x.closed_at.astimezone(here).date() if x.closed_at else None, x.amount if me.role == "manager" else None)
            for x in await complaints.recent(c, me, ALL, asset) if x.status != "cancelled"]


async def everything(c, me: Caller) -> list[Thing]:
    """All that is here now."""
    today, broken = await db.today(c), await complaints.broken(c)
    papers, kept, bought = await cover.papers(c), await assets.profiles(c), await assets.all_bought(c)
    names, costs = {p.id: p.name for p in await people.everyone(c)}, await complaints.ownership(c, me)
    out = []
    for a in await assets.everything(c):
        own = [k for k in papers if k.asset == a.id]
        now = {k.kind for k in own if k.ends >= today and (k.starts is None or k.starts <= today)}
        out.append(Thing(a.id, a.tag, a.name, a.place or "", kept[a.id].category or "", names.get(kept[a.id].keeper, ""), bool(now), "amc" in now, "warranty" in now,
                         bool(own) and not now and any(k.ends < today for k in own), broken.get(a.id, "fixed") != "fixed", costs.get(a.id), bought[a.id]["bought"]))
    return out


def most_repaired(found: list[Repair], most: int = 3) -> list[tuple[int, str, int, Decimal]]:
    """The things with the most reports: id, name, how many, and what they cost."""
    n, names = Counter(x.asset for x in found), {x.asset: x.name for x in found}
    paid = {id: sum((x.amount or Decimal(0) for x in found if x.asset == id), Decimal(0)) for id in n}
    return [(id, names[id], n[id], paid[id]) for id in sorted(n, key=lambda i: (-n[i], -paid[i], names[i]))[:most]]


async def life(c, me: Caller, asset: int) -> list[Event]:
    """From the day it was bought to the day it left, newest first. Staff see no price, and only their own reports."""
    boss, today, here = me.role == "manager", await db.today(c), await zone(c, me)
    bought, firms = (await assets.all_bought(c))[asset], {v.id: v.name for v in await vendors.everyone(c)}
    out, names = [], {p.id: p.name for p in await people.everyone(c)}
    if bought["bought"]:
        out.append((0, Event(bought["bought"], f"Bought from {bought['seller']}" if boss and bought["seller"] else "Bought", bought["price"] if boss else None)))
    paid = await cover.paid(c) if boss else {}
    for k in await cover.papers(c, asset):
        if k.file and k.covers_rest is False:
            continue                                     # one part of a paper that is shown already
        kind = "AMC" if k.kind == "amc" else cover.KINDS[k.kind].capitalize()
        if k.starts and k.starts <= today:
            out.append((1, Event(k.starts, f"{kind} with {firms[k.vendor]} began", paid[k.id]["cost"] if boss else None, "good")))
        if k.ends < today:
            out.append((2, Event(k.ends, f"{kind} with {firms[k.vendor]} ended")))
    for x in await repairs(c, me, asset):
        by = f" by {x.vendor}" if x.vendor else ""
        out.append((3, Event(x.reported, f"Reported: {x.problem}", tone="warn")))
        if x.closed:
            out.append((5, Event(x.closed, f"Repaired{by}: {x.problem}", x.amount, "good")))
    for x in await checks.of(c, asset, ALL):
        says = {"here": "Checked: here", "moved": f"Checked: moved, {x.note}", "missing": "Checked: not found", "damaged": f"Checked: damaged, {x.note}"}[x.found]
        out.append((4, Event(x.seen_at.astimezone(here).date(), f"{says} (by {names.get(x.seen_by, 'somebody who has left')})", tone="good" if x.found == "here" else "warn")))
    out += [(4, Event(on, "Serviced", tone="good")) for on in await upkeep.history(c, asset)]
    gone = (await assets.left(c)).get(asset)
    if gone:
        out.append((6, Event(gone.on, f"Retired: {assets.HOW[gone.how]}", gone.amount if boss else None)))
    return [e for _, e in sorted(out, key=lambda x: (x[1].on, x[0]), reverse=True)]
