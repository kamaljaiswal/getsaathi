"""Complaints, kept and found again."""
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

from agentkit.identity import Caller
from agentkit.storage import db

FIELDS = "id, asset, problem, part, raised_by, also, vendor, contract, covered, status, visit_day, amount, created_at, told_at, closed_at"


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
    amount: Decimal | None
    created_at: datetime
    told_at: datetime | None
    closed_at: datetime | None


async def open_on(c, asset: int) -> list[Complaint]:
    """Newest first."""
    found = await db.rows(c, f"select {FIELDS} from complaint where asset = %s and status not in ('closed', 'cancelled')"
                          " order by id desc", asset)
    return [_complaint(r) for r in found]


async def get(c, id: int) -> Complaint | None:
    row = await db.one(c, f"select {FIELDS} from complaint where id = %s for update", id)
    return _complaint(row) if row else None


async def recent(c, me: Caller, n: int = 10) -> list[Complaint]:
    """Newest first. A manager sees all, others what they reported."""
    found = await db.rows(c, f"select {FIELDS} from complaint where %s or raised_by = %s or %s = any(also)"
                             " order by id desc limit %s", me.role == "manager", me.id, me.id, n)
    return [_complaint(r) for r in found]


async def add(c, me: Caller, data: dict) -> int:
    row = await db.one(c, """insert into complaint (tenant, asset, problem, part, raised_by, vendor, contract, covered, status, told_at)
        values (%s, %s, %s, %s, %s, %s, %s, %s, %s, case when %s then now() end) returning id""",
                       me.tenant, data["asset"], data["problem"], data["part"] or None, me.id, data["vendor"], data["contract"],
                       data["covered"], "told" if data["tell"] else "open", data["tell"])
    return row["id"]


async def back_to_open(c, id: int) -> None:
    """The vendor never got our message."""
    await c.execute("update complaint set status = 'open', told_at = null where id = %s and status = 'told'", (id,))


async def told_again(c, id: int) -> None:
    await c.execute("update complaint set status = 'told', told_at = now() where id = %s and status = 'open'", (id,))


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
