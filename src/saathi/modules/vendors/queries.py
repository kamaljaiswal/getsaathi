"""The companies that repair things."""
from dataclasses import dataclass
from difflib import SequenceMatcher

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
    return [Caller(r["tenant"], r["id"], r["name"], "vendor", r["address"], r["language"], r["own_letters"]) for r in found]


async def get(c, id: int) -> Vendor:
    r = await db.one(c, "select * from vendor where id = %s", id)
    if not r:
        raise LookupError(f"no vendor {id}")
    return _vendor(r)


async def everyone(c) -> list[Vendor]:
    return [_vendor(r) for r in await db.rows(c, "select * from vendor order by id")]


async def remember_language(c, id: int, language: str, own_letters: bool = True) -> None:
    await c.execute("update vendor set language = %s, own_letters = %s where id = %s", (language, own_letters, id))


def named(words: str, there: list[Vendor]) -> Vendor | None:
    """The one they mean, also with a small slip. None: nobody we know, or two of them."""
    said = "".join(words.lower().split())
    fit = [v for v in there if (name := "".join(v.name.lower().split())) == said or min(len(said), len(name)) >= 4 and (
        name in said or said in name or SequenceMatcher(None, said, name).ratio() >= 0.85)]
    return fit[0] if len(fit) == 1 else next((v for v in fit if v.name.lower() == words.lower()), None)


async def add(c, me: Caller, name: str) -> Vendor:
    """Only the name. They get no message before somebody gives their number and they agree."""
    return _vendor(await db.one(c, "insert into vendor (tenant, name) values (%s, %s) returning *", me.tenant, name))


async def change(c, id: int, name: str, language: str, address: str | None, messages: bool, calls: bool) -> None:
    """The day they agreed stays, unless the number is new: then it is the day this was written down."""
    await c.execute("update vendor set name = %s, language = %s, own_letters = own_letters or language <> %s,"
                    " messages_ok_at = case when not %s then null when address is distinct from %s then now() else coalesce(messages_ok_at, now()) end,"
                    " calls_ok_at = case when not %s then null when address is distinct from %s then now() else coalesce(calls_ok_at, now()) end,"
                    " address = %s where id = %s", (name, language, language, messages, address, calls, address, address, id))


def _vendor(r: dict) -> Vendor:
    return Vendor(r["id"], r["name"], r["address"], r["language"], r["messages_ok_at"] is not None, r["calls_ok_at"] is not None)
