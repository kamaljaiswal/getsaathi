"""Questions about many things at once, or the whole life of one. Every number is counted here."""
from collections import Counter
from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from fastmcp import FastMCP
from fastmcp.dependencies import Depends
from pydantic import Field

from agentkit.identity import Caller, caller
from agentkit.storage import db
from agentkit.storage.db import tx
from saathi.modules import assets, checks, cover, complaints
from saathi.modules.stats import figures
from saathi.modules.stats.periods import period

router = FastMCP("stats", mask_error_details=True)
MANY = 40                        # names in one chat message
FEW = 3                          # of the oldest and of the newest
CALLED = {"covered": "with a warranty or an AMC", "without cover": "with neither a warranty nor an AMC", "without AMC": "without an AMC, though some have a warranty",
          "without warranty": "without a warranty, though some have an AMC"}
ONLY = "\nAnswer only what they asked, and leave the other lines out."
COPY = "\nThese numbers are counted for you: repeat them as they are, and never add up or count by yourself."


def _day(d: date) -> str:
    return f"{d.day} {d:%B %Y}"


def _fits(asked: str, has: str) -> bool:
    """"machines in the strength area" fits "strength area"."""
    small = {"the", "in", "at", "a", "all", "area", "machine", "machines", "asset", "assets", "items", "things", "equipment"}
    words = lambda t: {w.removesuffix("s") for w in t.lower().replace("-", " ").split()}  # noqa: E731
    want = words(asked) - small
    return bool(want) and want <= words(has)


def _some(found: list[figures.Thing]) -> str:
    """The first few with their day. The rest of that last day are counted, so that none looks older or newer than it is."""
    more = sum(x.bought == found[:FEW][-1].bought for x in found[FEW:])
    return ", ".join(f"{x.name} on {_day(x.bought)}" for x in found[:FEW]) + (f", and {more} more on that same day" if more else "")


def _bought(found: list[figures.Thing]) -> str:
    """Which were bought first and last. Never a price: staff read this too."""
    dated = sorted((x for x in found if x.bought), key=lambda x: (x.bought, x.name))
    if not dated:
        return "No purchase day is recorded for them."
    unknown = len(found) - len(dated)
    if len(dated) <= FEW:
        said = f"Bought, oldest first: {_some(dated)}."
    else:
        said = f"Oldest, bought first: {_some(dated)}. Newest, bought last: {_some(sorted(dated, key=lambda x: (-x.bought.toordinal(), x.name)))}."
    return said + (f" The purchase day of {unknown} is not recorded." if unknown else "")


@router.tool(name="assets", meta={"roles": ["staff", "manager"], "kind": "read"})
async def count_assets(
    keeper: Annotated[str, Field(description="Only what this person keeps: their name, or 'me'. Empty for everybody.")] = "",
    category: Annotated[str, Field(description="Only this kind, in their words, such as 'cardio'. Empty for all kinds.")] = "",
    place: Annotated[str, Field(description="Only what is in this place, such as 'reception'. Empty for all places.")] = "",
    only: Annotated[Literal["", "covered", "under AMC", "under warranty", "without cover", "without AMC", "without warranty", "cover ended", "never covered", "broken"], Field(
        description="Only those that stand like this. 'covered' is a warranty or an AMC, 'without cover' is neither. If they name only one of the two, choose that one: 'not in AMC' is 'without AMC'. Empty for all.")] = "",
    me: Caller = Depends(caller),
) -> str:
    """Count the assets, list them, tell which were bought first and last, and for an admin add up what they cost in all. For "how many", "total value", "which cost most", "which is oldest or newest", "what does Ravi keep", "summary of the place"."""
    async with tx(me.tenant) as c:
        found = await figures.everything(c, me)
    who = me.name if keeper.strip().lower() in ("me", "i", "my", "myself") else keeper.strip()
    for asked, field in ((who, "keeper"), (category, "category"), (place, "place")):
        if asked.strip():
            known = sorted({getattr(x, field) for x in found if getattr(x, field)})
            kept = [x for x in found if _fits(asked, getattr(x, field))]
            if not kept and not (field == "category" and [x for x in found if _fits(asked, x.name)]):
                return f"Nothing on record has the {field} {asked.strip()}. On record are: {', '.join(known) or 'none'}."
            found = kept or [x for x in found if _fits(asked, x.name)]
    stands = {"covered": lambda x: x.covered, "without cover": lambda x: not x.covered, "under AMC": lambda x: x.amc, "without AMC": lambda x: not x.amc,
              "under warranty": lambda x: x.warranty, "without warranty": lambda x: not x.warranty, "cover ended": lambda x: x.ended,
              "never covered": lambda x: not x.covered and not x.ended, "broken": lambda x: x.broken}
    found = [x for x in found if not only or stands[only](x)]
    asked = ", ".join(x for x in (who and f"kept by {who}", category.strip(), place.strip(), CALLED.get(only, only)) if x)
    lines = [f"{len(found)} assets{f' ({asked})' if asked else ' on record'}."]
    if not only and found:
        lines.append(f"With a warranty or AMC in force: {sum(x.covered for x in found)} (under AMC: {sum(x.amc for x in found)}, under warranty: {sum(x.warranty for x in found)}). With neither: {sum(not x.covered for x in found)}, of which {sum(x.ended for x in found)} had one that ended. Broken now: {sum(x.broken for x in found)}.")
    if not only and not category and len(found) > 1:
        kinds = Counter(x.category or "no category" for x in found)
        lines.append("By category: " + ", ".join(f"{k}: {n}" for k, n in kinds.most_common()) + ".")
    if not only and found:
        lines.append(_bought(found))
    if me.role == "manager" and found and not only:                   # a list of what has no cover is not about money
        total = lambda k: sum((x.cost[k] or Decimal(0) for x in found), Decimal(0))  # noqa: E731
        unknown = sum(x.cost["price"] is None for x in found)
        lines.append(f"Money on record: purchase {complaints.rupees(total('price'))}, warranty and AMC {complaints.rupees(total('cover_cost'))}, repairs {complaints.rupees(total('repair_cost'))}, "
                     f"total {complaints.rupees(total('total'))}.{f' The price of {unknown} is not recorded.' if unknown else ''} This is what was paid, not what they are worth today.")
        top = sorted(found, key=lambda x: (-x.cost["total"], x.name))[:3]
        lines.append("Cost most in all: " + ", ".join(f"{x.name} {complaints.rupees(x.cost['total'])}" for x in top) + ".")
    if me.role != "manager" and not only:
        lines.append("If they ask for costs: these are shown to admins only.")
    names = [f"{x.name} ({x.tag})" for x in found]
    lines.append("They are: " + ", ".join(names[:MANY]) + (f", and {len(names) - MANY} more on the Assets page" if len(names) > MANY else "") + ".") if names else None
    return "\n".join(lines) + ONLY + COPY


@router.tool(name="repairs", meta={"roles": ["manager"], "kind": "read"})
async def count_repairs(
    when: Annotated[str, Field(description="The period in simple English: 'this month', 'last month', 'this year', 'last 30 days', 'November 2026', 'this financial year'. Empty for all time.")] = "",
    vendor: Annotated[str, Field(description="Only this vendor's, by name. Empty for all.")] = "",
    machine: Annotated[str, Field(description="Only this machine's, in the person's words, in English letters. Empty for all.")] = "",
    me: Caller = Depends(caller),
) -> str:
    """Count complaints and repairs, and add up what was spent on them, for a period. For "how many complaints this month", "spent on repairs this year", "which vendor has most", "what breaks down most often"."""
    async with tx(me.tenant) as c:
        span = period(when, await db.today(c))
        if not span:
            return f"I do not understand the period {when}. Ask them for a month, a year, or the last so many days."
        things = assets.find(machine, await assets.everything(c, retired=True)) if machine.strip() else []
        if machine.strip() and len(things) != 1:
            return assets.which(things) if things else f"I found no {me.manner.thing} called {machine}."
        found = await figures.repairs(c, me, things[0].id if things else None)
    if vendor.strip():
        found = [x for x in found if x.vendor and _fits(vendor, x.vendor)]
    start, end, said = span
    of = "".join((f" of {things[0].name}" if things else "", f" with {vendor.strip()}" if vendor.strip() else ""))
    came, closed = [x for x in found if start <= x.reported <= end], [x for x in found if x.closed and start <= x.closed <= end]
    still = [x for x in found if x.status != "closed"]
    paid = sum((x.amount or Decimal(0) for x in closed), Decimal(0))
    if not came and not closed and not still:
        return f"No complaint or repair{of} is on record {said}, so nothing was spent on repairs."
    lines = [f"Complaints{of} reported {said}: {len(came)}. Repairs closed {said}: {len(closed)}, and {complaints.rupees(paid)} was paid for them.", f"Open now: {len(still)}."]
    if unknown := sum(x.amount is None for x in closed):
        lines.append(f"What {unknown} of the closed ones cost is not recorded.")
    if still:
        lines.append("Open by vendor: " + ", ".join(f"{k}: {n}" for k, n in Counter(x.vendor or "no vendor yet" for x in still).most_common()) + ".")
        lines.append("Open: " + "; ".join(f"{x.name}: {x.problem}" for x in still[:10]) + (f"; and {len(still) - 10} more" if len(still) > 10 else "") + ".")
    if came and not things:
        lines.append(f"Reported most often {said}: " + "; ".join(f"{name}, {n} time{'' if n == 1 else 's'}" for _, name, n, _ in figures.most_repaired(came)) + ".")
    if closed and not vendor.strip():
        by = Counter(x.vendor or "no vendor" for x in closed)
        cost = lambda v: sum((x.amount or Decimal(0) for x in closed if (x.vendor or "no vendor") == v), Decimal(0))  # noqa: E731
        lines.append(f"Closed by vendor {said}: " + "; ".join(f"{v}: {n}, paid {complaints.rupees(cost(v))}" for v, n in by.most_common()) + ".")
    if closed and not things:
        spent = [x for x in sorted(figures.most_repaired(closed, len(closed)), key=lambda x: -x[3]) if x[3]][:3]
        lines += [f"Repairs cost most {said}: " + ", ".join(f"{name} {complaints.rupees(p)}" for _, name, _, p in spent) + "."] if spent else []
    return "\n".join(lines) + COPY


@router.tool(name="life", meta={"roles": ["staff", "manager"], "kind": "read"})
async def life_of_one(
    machine: Annotated[str, Field(description="The person's own words for the machine, such as 'T3' or 'the hall one', in English letters.")],
    me: Caller = Depends(caller),
) -> str:
    """Tell all about one asset: place, keeper, model, serial number, when bought, cover, last check, and its history of repairs. Also the facts for "repair or replace?"."""
    async with tx(me.tenant) as c:
        everything = await assets.everything(c, retired=True)
        found = assets.find(machine, everything) if machine.strip() else []
        if len(found) != 1:
            return assets.which(found) if found or not machine.strip() else f"I found no {me.manner.thing} called {machine}."
        [a] = found
        b, events = (await assets.all_bought(c))[a.id], await figures.life(c, me, a.id)
        now = next((x for x in await figures.everything(c, me) if x.id == a.id), None)
        stands = cover.phrase(await cover.decide(c, a.id, None), None)
        seen = next(iter(await checks.of(c, a.id, 1)), None)
        here = await figures.zone(c, me)
    known = lambda x: x or "not recorded"  # noqa: E731
    lines = [f"{a.name}, tag {a.tag}. Place: {known(a.place)}. Kind: {known(now and now.category)}. Kept by: {known(now and now.keeper)}.",
             f"Model: {known(b['model'])}. Serial number: {known(b['serial'])}. Bought: {_day(b['bought']) if b['bought'] else 'day not recorded'}.",
             stands if now else "It has been retired and is not here any more.",
             f"Last check: {_day(seen.seen_at.astimezone(here).date())}." if seen else "Nobody has checked it yet."]
    if now and now.cost:
        lines.append(f"Paid in all: {complaints.rupees(now.cost['total'])}, of which repairs {complaints.rupees(now.cost['repair_cost'])}. Whether to replace it is for the admin to decide: give the facts, no advice.")
    lines.append("History, newest first: " + ("; ".join(f"{_day(e.on)}: {e.what}{f' ({complaints.rupees(e.amount)})' if e.amount is not None else ''}" for e in events[:15]) or "nothing on record") + ".")
    if me.role != "manager":
        lines.append("Only their own reports are in this history, and prices and repair costs are shown to admins only. An admin sees all.")
    return "\n".join(lines) + COPY
