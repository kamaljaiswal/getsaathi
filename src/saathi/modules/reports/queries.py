"""The reports of a place, and how far each one is."""
from dataclasses import dataclass
from datetime import date, datetime

from psycopg.types.json import Jsonb

from agentkit.storage import db

FIELDS = "id, first_day, last_day, asked_by, state, figures, look, tries, since, session, turn, created_at, done_at"


@dataclass(frozen=True)
class Report:
    id: int
    first_day: date
    last_day: date
    asked_by: int | None
    state: str                   # waiting | making | ready | failed
    figures: dict
    look: dict
    tries: int
    since: datetime | None       # when this try began
    session: str | None
    turn: str | None
    created_at: datetime
    done_at: datetime | None


async def begin(c, tenant: int, first: date, last: date, by: int | None, figures: dict, look: dict) -> int | None:
    """None: one is being made already."""
    row = await db.one(c, "insert into report (tenant, first_day, last_day, asked_by, figures, look) values (%s, %s, %s, %s, %s, %s)"
                          " on conflict (tenant) where state in ('waiting','making') do nothing returning id", tenant, first, last, by, Jsonb(figures), Jsonb(look))
    return row and row["id"]


async def get(c, id: int) -> Report | None:
    row = await db.one(c, f"select {FIELDS} from report where id = %s", id)
    return Report(**row) if row else None


async def recent(c, n: int = 26) -> list[Report]:
    """Newest first."""
    return [Report(**r) for r in await db.rows(c, f"select {FIELDS} from report order by id desc limit %s", n)]


async def pdf(c, id: int) -> bytes | None:
    row = await db.one(c, "select pdf from report where id = %s and state = 'ready'", id)
    return bytes(row["pdf"]) if row else None


async def lately(c) -> int:
    """How many were asked for in the last day."""
    return (await db.one(c, "select count(*) as n from report where created_at > now() - interval '1 day'"))["n"]


async def until(c, last: date) -> bool:
    """Is there one for the week that ends on this day? One that started by itself and failed counts too: it is not begun again and again."""
    return bool(await db.one(c, "select 1 as yes from report where last_day = %s and (state <> 'failed' or asked_by is null) limit 1", last))


async def to_do(c) -> list[dict]:
    """Of every place: only the numbers of place and report."""
    return await db.rows(c, "select tenant, id from reports_to_do()")


async def making(c, id: int) -> None:
    """Counted before anything is asked of the agent, so what fails at once is not tried for ever."""
    await c.execute("update report set state = 'making', since = now(), tries = tries + 1, session = null, turn = null where id = %s", (id,))


async def opened(c, id: int, session: str) -> None:
    await c.execute("update report set session = %s where id = %s", (session, id))


async def started(c, id: int, turn: str) -> None:
    await c.execute("update report set turn = %s where id = %s", (turn, id))


async def retry(c, id: int) -> None:
    await c.execute("update report set state = 'waiting', session = null, turn = null where id = %s", (id,))


async def ready(c, id: int, raw: bytes) -> None:
    await c.execute("update report set state = 'ready', pdf = %s, done_at = now(), session = null, turn = null where id = %s", (raw, id))


async def failed(c, id: int) -> None:
    await c.execute("update report set state = 'failed', done_at = now(), session = null, turn = null where id = %s", (id,))
