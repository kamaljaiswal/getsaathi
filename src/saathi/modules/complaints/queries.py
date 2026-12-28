"""Complaints, kept and found again."""
from dataclasses import dataclass
from datetime import date, datetime, time
from decimal import Decimal

from agentkit.identity import Caller
from agentkit.storage import db
from saathi.modules.complaints import rules

FIELDS = "id, asset, problem, part, raised_by, also, vendor, contract, covered, status, visit_day, visit_time, amount, created_at, told_at, closed_at, quote, quote_ok, nudged_at, silent_at, urgent"


@dataclass(frozen=True)
class Complaint:
    id: int
    asset: int
    problem: str
    part: str | None
    raised_by: int
    also: tuple[int, ...]        # others who reported the same
    vendor: int | None
    contract: int | None
    covered: bool | None         # None: not known
    status: str                  # open | told | visit | refused | fixed | closed | cancelled
    visit_day: date | None
    visit_time: time | None
    amount: Decimal | None
    created_at: datetime
    told_at: datetime | None
    closed_at: datetime | None
    quote: Decimal | None        # what the vendor asks for it
    quote_ok: bool | None        # did a manager agree? None: not answered
    nudged_at: datetime | None = None    # when a silent vendor was reminded
    silent_at: datetime | None = None    # when the managers heard of it
    urgent: bool = False


async def open_on(c, asset: int) -> list[Complaint]:
    """Newest first."""
    found = await db.rows(c, f"select {FIELDS} from complaint where asset = %s and status not in ('closed', 'cancelled')"
                          " order by id desc", asset)
    return [_complaint(r) for r in found]


async def several(c, asset: int) -> bool:
    """Is or was there more than one lately? Then its name alone does not say which."""
    return (await db.one(c, "select count(*) as n from complaint where asset = %s and status <> 'cancelled'"
                            " and coalesce(closed_at, now()) > now() - interval '1 day'", asset))["n"] > 1


async def get(c, id: int) -> Complaint | None:
    row = await db.one(c, f"select {FIELDS} from complaint where id = %s for update", id)
    return _complaint(row) if row else None


async def recent(c, me: Caller, n: int = 10, asset: int | None = None) -> list[Complaint]:
    """Newest first: the last `n`, and every older one that is still open. A manager sees all, others what they reported."""
    found = await db.rows(c, f"""with mine as (select *, row_number() over (order by id desc) as nth from complaint
        where (%s or raised_by = %s or %s = any(also)) and (%s::int is null or asset = %s))
        select {FIELDS} from mine where nth <= %s or status not in ('closed', 'cancelled') order by id desc""", me.role == "manager", me.id, me.id, asset, asset, n)
    return [_complaint(r) for r in found]


async def broken(c) -> dict[int, str]:
    """How each thing that is not in order stands. For everybody: it stops them from reporting it twice."""
    found = await db.rows(c, "select asset, status from complaint where status not in ('closed', 'cancelled') order by status = 'fixed' desc, id")
    return {r["asset"]: r["status"] for r in found}      # one still broken hides one that is fixed


async def spent(c, me: Caller) -> dict[int, Decimal]:
    """What the repairs of each thing cost. For managers only."""
    if me.role != "manager":
        return {}
    return {r["asset"]: r["total"] for r in await db.rows(
        c, "select asset, sum(amount) as total from complaint where status = 'closed' and amount is not null group by asset")}


async def add(c, me: Caller, data: dict) -> int:
    row = await db.one(c, """insert into complaint (tenant, asset, problem, part, raised_by, vendor, contract, covered, status, urgent, told_at)
        values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, case when %s then now() end) returning id""",
                       me.tenant, data["asset"], data["problem"], data["part"] or None, me.id, data["vendor"], data["contract"],
                       data["covered"], "told" if data["tell"] else "open", bool(data.get("urgent")), data["tell"])
    return row["id"]


async def waiting(c, vendor: int) -> list[Complaint]:
    """What this vendor was asked to repair and has not finished, oldest first."""
    found = await db.rows(c, f"select {FIELDS} from complaint where vendor = %s and status in ('told', 'visit') order by id", vendor)
    return [_complaint(r) for r in found]


async def no_day_yet(c) -> list[Complaint]:
    """With a vendor who owes us a day, and the managers do not know. A price that waits for a manager is not the vendor's delay."""
    found = await db.rows(c, f"select {FIELDS} from complaint where status = 'told' and silent_at is null"
                             " and not (quote is not null and quote_ok is null) order by id for update")
    return [_complaint(r) for r in found]


async def nudged(c, id: int) -> None:
    await c.execute("update complaint set nudged_at = now() where id = %s", (id,))


async def silent(c, id: int) -> None:
    await c.execute("update complaint set silent_at = now() where id = %s", (id,))


async def hurry(c, id: int) -> None:
    await c.execute("update complaint set urgent = true where id = %s", (id,))


async def repaired_by(c, asset: int) -> list[int]:
    """The vendors who repaired it, the last one first."""
    return [r["vendor"] for r in await db.rows(c, "select vendor from complaint where asset = %s and status = 'closed' and vendor is not null order by closed_at desc", asset)]


async def unfinished(c, me: Caller) -> list[Complaint]:
    """What may be working again. A manager also sees what others say is fixed."""
    found = await db.rows(c, f"select {FIELDS} from complaint where status in ('open', 'told', 'visit', 'refused')"
                             " or (status = 'fixed' and %s) order by id", me.role == "manager")
    return [_complaint(r) for r in found]


async def move(c, x: Complaint, to: str, visit_day: date | None = None, visit_time: time | None = None, amount: str | None = None) -> None:
    """The only way to a new status, but for the first."""
    if not rules.may_move(x.status, to):
        raise ValueError(f"a complaint cannot go from {x.status} to {to}")
    await c.execute("""update complaint set status = %s, visit_day = coalesce(%s, visit_day),
        visit_time = case when %s then %s else visit_time end, amount = coalesce(%s::numeric, amount),
        told_at = case when %s = 'told' then now() else told_at end, nudged_at = case when %s <> 'told' then nudged_at end,
        silent_at = case when %s <> 'told' then silent_at end, closed_at = case when %s = 'closed' then now() end where id = %s""",
                    (to, visit_day, visit_day is not None, visit_time, amount, to, to, to, to, x.id))


def stamp(x: Complaint) -> str:
    """How it stood when we asked somebody about it."""
    return f"{x.status} {x.told_at}"


async def back_to_open(c, id: int) -> None:
    """The vendor never got our message."""
    await c.execute("update complaint set status = 'open', told_at = null where id = %s and status = 'told'", (id,))


async def give_to(c, id: int, vendor: int | None) -> None:
    """Whoever was asked now is the one we wait for. None: no vendor did it."""
    await c.execute("update complaint set vendor = %s, quote = case when vendor = %s then quote end, quote_ok = case when vendor = %s then quote_ok end"
                    " where id = %s", (vendor, vendor, vendor, id))


async def covered_by(c, id: int, contract: int | None, covered: bool | None) -> None:
    """Whose paper it is under, once somebody else is to repair it."""
    await c.execute("update complaint set contract = %s, covered = %s where id = %s", (contract, covered, id))


async def wait_again(c, id: int) -> None:
    """A manager has answered their price just now: until then they were not silent, but waiting for us."""
    await c.execute("update complaint set told_at = now(), nudged_at = null, silent_at = null where id = %s and status = 'told'", (id,))


async def quote(c, id: int, cost: str, ok: bool | None = None) -> None:
    await c.execute("update complaint set quote = %s, quote_ok = %s where id = %s", (cost, ok, id))


async def describe(c, id: int, problem: str) -> None:
    """All that is known now, in the words of everybody who reported it."""
    await c.execute("update complaint set problem = %s where id = %s", (problem, id))


async def join(c, me: Caller, id: int) -> None:
    await c.execute("update complaint set also = array_append(also, %s) where id = %s and raised_by <> %s and not %s = any(also)",
                    (me.id, id, me.id, me.id))


async def place(c) -> str:
    """What this place is called."""
    return (await db.one(c, "select name from tenant where id = current_setting('app.tenant')::int"))["name"]


def _complaint(row: dict) -> Complaint:
    return Complaint(**{**row, "also": tuple(row["also"])})
