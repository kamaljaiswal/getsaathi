"""The people of a place."""
from datetime import datetime

from agentkit.identity import Caller
from agentkit.storage import db
from saathi.modules.people.rules import Member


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


async def member(c, id: int) -> Member | None:
    """Their place in the team, also if they have left."""
    row = await db.one(c, "select id, name, role, owner, active, address, number_changed_at from person where id = %s", id)
    return Member(**row) if row else None


async def everyone(c) -> list[Caller]:
    return [_caller(r) for r in await db.rows(c, "select * from person where active order by id")]


async def managers(c) -> list[Caller]:
    """Those we can write to."""
    return [_caller(r) for r in await db.rows(
        c, "select * from person where role = 'manager' and active and address is not null order by id")]


async def remember_language(c, id: int, language: str, own_letters: bool = True) -> None:
    await c.execute("update person set language = %s, own_letters = %s where id = %s", (language, own_letters, id))


async def change(c, id: int, name: str, role: str, language: str, address: str | None) -> None:
    """A new number is noted: for a day nothing about people may be changed from it."""
    await c.execute("update person set name = %s, role = %s, language = %s, own_letters = own_letters or language <> %s,"
                    " number_changed_at = case when address is distinct from %s then now() else number_changed_at end, address = %s"
                    " where id = %s", (name, role, language, language, address, address, id))


async def changed_at(c, id: int) -> datetime | None:
    """When they last got another role or number. What was written to them before that was for who they were then."""
    row = await db.one(c, "select max(at) as at from activity where kind = 'people' and (detail ->> 'person')::int = %s"
                          " and (detail ->> 'rank' = 'true' or detail ->> 'number' = 'true')", id)
    return row["at"]


def _caller(row: dict) -> Caller:
    return Caller(row["tenant"], row["id"], row["name"], row["role"], row["address"] or "", row["language"], row["own_letters"])
