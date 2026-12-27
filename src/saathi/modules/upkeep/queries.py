from dataclasses import dataclass
from datetime import date, timedelta

from agentkit.identity import Caller
from agentkit.storage import db
from saathi.modules.upkeep.rules import SOON, after, stage


@dataclass(frozen=True)
class Plan:
    asset: int
    every: int                   # months
    due: date
    last: date | None = None     # when it was last done


FIND = ("select p.asset, p.every, p.due, (select max(d.done_on) from service_done d where d.asset = p.asset) as last"
        " from service_plan p where p.every is not null")


async def plans(c) -> dict[int, Plan]:
    return {r["asset"]: Plan(**r) for r in await db.rows(c, FIND)}


async def plan(c, asset: int) -> Plan | None:
    found = await db.one(c, FIND + " and p.asset = %s", asset)
    return Plan(**found) if found else None


async def due(c, until: date) -> list[Plan]:
    """Every service due by this day, the overdue ones too, the oldest first."""
    return [Plan(**r) for r in await db.rows(c, FIND + " and p.due <= %s order by p.due, p.asset", until)]


async def schedule(c, me: Caller, asset: int, every: int | None, due: date | None) -> None:
    """every None: no more regular service. What was done stays in the history."""
    await c.execute("insert into service_plan (tenant, asset, every, due) values (%s, %s, %s, %s)"
                    " on conflict (asset) do update set every = excluded.every, due = excluded.due,"
                    " told = case when service_plan.due = excluded.due then service_plan.told end, reached = true", (me.tenant, asset, every, due))


async def done(c, me: Caller, asset: int, on: date) -> date | None:
    """Writes it down and gives the next due day. None: there is no schedule."""
    now = await plan(c, asset)
    if not now:
        return None
    await c.execute("insert into service_done (tenant, asset, done_on, done_by) values (%s, %s, %s, %s) on conflict (asset, done_on) do nothing",
                    (me.tenant, asset, on, me.id))
    next_due = after(max(on, now.last or on), now.every)      # an older service, written down late, does not pull it back
    await c.execute("update service_plan set due = %s, told = null, reached = true where asset = %s", (next_due, asset))
    return next_due


async def history(c, asset: int) -> list[date]:
    return [r["done_on"] for r in await db.rows(c, "select done_on from service_done where asset = %s order by done_on desc", asset)]


async def untold(c, today: date, missed: bool = False) -> list[Plan]:
    """What the admin has not heard of at this stage. `missed`: only what was said and did not arrive."""
    out = []
    for r in await db.rows(c, "select asset, every, due, told, reached from service_plan where every is not null and due <= %s order by due, asset",
                           today + timedelta(days=SOON)):
        said = r["told"] == stage(r["due"], today)
        if (said and not r["reached"]) if missed else not said:
            out.append(Plan(r["asset"], r["every"], r["due"]))
    return out


async def told(c, found: list[Plan], today: date) -> None:
    for p in found:
        await c.execute("update service_plan set told = %s, reached = true where asset = %s", (stage(p.due, today), p.asset))


async def not_told(c, assets: list[int]) -> None:
    await c.execute("update service_plan set reached = false where asset = any(%s)", (assets,))
