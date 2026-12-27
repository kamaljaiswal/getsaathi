"""The database: one pool, one transaction at a time, and only the rows of the tenant it was opened for."""
from contextlib import asynccontextmanager
from datetime import date, datetime, time

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import AsyncConnectionPool

from agentkit.identity import Caller

_url: str = ""
_fixed_today: date | None = None
_pool: AsyncConnectionPool | None = None


def configure(url: str, fixed_today: date | None = None) -> None:
    """The app's own address, not the owner's: row-level security does not apply to an owner."""
    global _url, _fixed_today
    _url, _fixed_today = url, fixed_today


async def open_pool() -> None:
    global _pool
    if not _url:
        raise RuntimeError("call db.configure first")
    pool = AsyncConnectionPool(_url, min_size=1, max_size=10, open=False, kwargs={"row_factory": dict_row},
                               check=AsyncConnectionPool.check_connection)
    try:
        await pool.open(wait=True, timeout=30)
    except BaseException:
        await pool.close()
        raise
    _pool = pool


async def close_pool() -> None:
    global _pool
    pool, _pool = _pool, None
    if pool:
        await pool.close()


@asynccontextmanager
async def tx(tenant: int | None = None):
    """One transaction. Without a tenant it sees the queues, and nobody's own rows."""
    if _pool is None:
        raise RuntimeError("the pool is not open")
    async with _pool.connection() as c, c.transaction():
        await c.execute("select set_config('app.tenant', %s, true)", (str(tenant) if tenant is not None else "",))
        yield c


async def one(c, sql: str, *args) -> dict | None:
    return await (await c.execute(sql, args or None)).fetchone()


async def rows(c, sql: str, *args) -> list[dict]:
    return await (await c.execute(sql, args or None)).fetchall()


async def today(c) -> date:
    """The day it is where the tenant is."""
    if _fixed_today:
        return _fixed_today
    found = await one(c, "select (now() at time zone timezone)::date as day from tenant"
                         " where id = nullif(current_setting('app.tenant', true), '')::int")
    if not found:
        raise RuntimeError("today() needs a transaction opened for a tenant")
    return found["day"]


async def now(c) -> datetime:
    """The time on the clock where the tenant is. On a fixed day it is always midnight, so that no hour has passed."""
    if _fixed_today:
        return datetime.combine(_fixed_today, time())
    found = await one(c, "select now() at time zone timezone as at from tenant"
                         " where id = nullif(current_setting('app.tenant', true), '')::int")
    if not found:
        raise RuntimeError("now() needs a transaction opened for a tenant")
    return found["at"]


async def logged(c, kind: str, first: date, last: date) -> list[dict]:
    """The details of what was logged on these days, as the calendar goes there."""
    found = await rows(c, "select a.detail from activity a join tenant t on t.id = a.tenant where a.kind = %s and (a.at at time zone t.timezone)::date between %s and %s", kind, first, last)
    return [r["detail"] for r in found]


async def log(c, me: Caller | None, kind: str, **detail) -> None:
    """What happened, for the owner to look back on. Never what people wrote."""
    if me and me.role == "vendor":
        detail["vendor"] = me.id
    person = me.id if me and me.role != "vendor" else None
    await c.execute("insert into activity (tenant, person, kind, detail)"
                    " values (current_setting('app.tenant')::int, %s, %s, %s)", (person, kind, Jsonb(detail)))
