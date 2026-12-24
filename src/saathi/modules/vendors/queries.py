"""The companies that repair things."""
from dataclasses import dataclass

from agentkit.identity import Caller
from agentkit.storage import db


@dataclass(frozen=True)
class Vendor:
    id: int
    name: str
    address: str | None
    language: str
    messages_ok: bool            # they agreed to get messages
    calls_ok: bool


async def at(address: str) -> list[Caller]:
    """One vendor may work for several places, so there can be more than one."""
    async with db.tx() as c:
        found = await db.rows(c, "select * from vendor_at(%s) order by tenant", address)
    return [Caller(r["tenant"], r["id"], r["name"], "vendor", r["address"], r["language"]) for r in found]


async def get(c, id: int) -> Vendor:
    r = await db.one(c, "select * from vendor where id = %s", id)
    if not r:
        raise LookupError(f"no vendor {id}")
    return _vendor(r)


async def everyone(c) -> list[Vendor]:
    return [_vendor(r) for r in await db.rows(c, "select * from vendor order by id")]


def _vendor(r: dict) -> Vendor:
    return Vendor(r["id"], r["name"], r["address"], r["language"], r["messages_ok_at"] is not None, r["calls_ok_at"] is not None)
