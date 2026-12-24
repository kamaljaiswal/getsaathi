"""The people of a place."""
from agentkit.identity import Caller
from agentkit.storage import db


async def at(address: str) -> Caller | None:
    """Who writes from this address. Asked before we know the tenant, so it opens its own transaction."""
    async with db.tx() as c:
        row = await db.one(c, "select * from person_at(%s)", address)
    return _caller(row) if row else None


async def get(c, id: int) -> Caller:
    row = await db.one(c, "select * from person where id = %s", id)
    if not row:
        raise LookupError(f"no person {id}")
    return _caller(row)


async def everyone(c) -> list[Caller]:
    return [_caller(r) for r in await db.rows(c, "select * from person where active order by id")]


async def managers(c) -> list[Caller]:
    """Those we can write to."""
    return [_caller(r) for r in await db.rows(
        c, "select * from person where role = 'manager' and active and address is not null order by id")]


async def remember_language(c, id: int, language: str) -> None:
    await c.execute("update person set language = %s where id = %s", (language, id))


def _caller(row: dict) -> Caller:
    return Caller(row["tenant"], row["id"], row["name"], row["role"], row["address"] or "", row["language"])
