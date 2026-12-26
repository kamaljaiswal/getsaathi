"""What things and their repairs cost, short enough to be heard. For admins only, whatever the agent asks for.

The counting is the chat's own, so a call and the chat never tell two different sums."""
import re
from decimal import Decimal

from agentkit.identity import Caller
from agentkit.storage import db
from saathi.modules import assets, complaints, people, stats, vendors

ADMINS = "Costs and figures are told to admins only."
WHEN = "I did not understand which time that is. Which month or year do you mean?"


def asked(words: str) -> list[str] | None:
    """What stands behind "costs": the period and the thing, either may be missing. None: this is not about costs."""
    got = re.match(r"\s*costs?\b(.*)", words, re.I | re.S)
    return [x.strip() for x in got[1].split(",") if x.strip()] if got else None


async def told(c, me: Caller, about: list[str]) -> str:
    if me.role != "manager":
        return ADMINS
    today, everything = await db.today(c), await assets.everything(c, retired=True)
    when = next((x for x in about if stats.period(x, today)), "")
    machine = next((x for x in about if x != when and assets.find(x, everything)), "")
    if left := [x for x in about if x not in (when, machine)]:       # never a sum for something they did not ask
        return WHEN if not when else f"I do not find {left[0]} in the records."
    span = stats.period(when, today)
    found = assets.find(machine, everything) if machine else []
    if machine and len(found) != 1:
        return f"Which one: {' or '.join(a.name for a in found[:3])}?"
    one, (start, end, said) = found[0] if found else None, span
    all_ = await stats.everything_repaired(c, me, one.id if one else None)
    closed = [x for x in all_ if x.closed and start <= x.closed <= end]
    came = sum(start <= x.reported <= end for x in all_)
    paid, unknown = sum((x.amount or Decimal(0) for x in closed), Decimal(0)), sum(x.amount is None for x in closed)
    of = f" of {one.name}" if one else ""
    lines = [f"{complaints.rupees(paid)} is on record for {_n(len(closed), 'repair')}{of} {said}." if closed else f"No repair{of} was finished {said}, so nothing was spent."]
    if unknown:
        lines.append(f"The cost of {unknown} of them is not recorded.")
    if closed and not one and (top := max(stats.most_repaired(closed, len(closed)), key=lambda x: x[3]))[3]:
        lines.append(f"{top[1]} cost most, {complaints.rupees(top[3])}.")
    lines.append(f"{_n(came, 'fault')} reported {said}, {sum(x.status != 'closed' for x in all_)} open now.")
    if said == "in all":                                 # "what has it cost us in total?" means more than its repairs
        owned = await complaints.ownership(c, me)
        mine = [owned[one.id]] if one else list(owned.values())
        total = lambda k: complaints.rupees(sum((x[k] or Decimal(0) for x in mine), Decimal(0)))  # noqa: E731
        lines[0] = (f"Total on record{of}: {total('total')}. Purchase {total('bought_for')}, warranty and AMC {total('cover_cost')}, repairs {total('repair_cost')}.")
    return " ".join(lines)


async def who_told(c, me: Caller, asset: int) -> str:
    """Who reported it and on which day, and what has happened since."""
    open_ = [x for x in await complaints.open_on(c, asset) if x.status != "fixed"]
    if not open_:
        return ""
    x = open_[0]
    who, firm = await people.get(c, x.raised_by), await vendors.get(c, x.vendor) if x.vendor else None
    on = (await db.one(c, "select (%s::timestamptz at time zone timezone)::date as day from tenant where id = %s", x.created_at, me.tenant))["day"]
    stands = "no vendor has been told yet" if x.status == "open" else complaints.progress(x, firm and firm.name)
    return f"{who.name} reported it on {on.day} {on:%B}: {x.problem}. Now: {stands}."


def _n(n: int, what: str) -> str:
    return f"{n} {what}{'' if n == 1 else 's'}"
