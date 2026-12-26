"""A thing that has left the place. It is off the list, and its record stays."""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from agentkit.identity import Caller
from agentkit.storage import db
from saathi.modules.assets import queries, rules

HOW = {"sold": "sold", "scrapped": "scrapped", "given": "given away", "lost": "lost or stolen"}


@dataclass(frozen=True)
class Left:
    on: date
    how: str                     # one of HOW
    amount: Decimal | None       # what a buyer paid. For admins only
    by: int | None


async def left(c) -> dict[int, Left]:
    return {r["id"]: Left(r["retired_on"], r["retired_how"], r["retired_for"], r["retired_by"]) for r in await db.rows(
        c, "select id, retired_on, retired_how, retired_for, retired_by from asset where retired_on is not null order by retired_on desc, id desc")}


async def gone(c, words: str) -> str:
    """These words fit one that has left better than any that is here: say so, and never answer about its neighbour. Empty if not."""
    away = await left(c) if words.strip() else {}
    found = rules.find(words, await queries.everything(c, retired=True)) if away else []
    if len(found) != 1 or found[0].id not in away:
        return ""
    x = away[found[0].id]
    return f"{found[0].name} is not here any more: it was {HOW[x.how]}. It was taken off the list on {x.on.day} {x.on:%B %Y}."


async def leave(c, me: Caller, id: int, how: str, amount: str | None) -> bool:
    return bool(await db.one(c, "update asset set retired_on = %s, retired_how = %s, retired_for = %s::numeric, retired_by = %s"
                                " where id = %s and retired_on is null returning id", await db.today(c), how, amount, me.id, id))


async def back(c, id: int) -> bool:
    """It was a mistake, or it was found again."""
    return bool(await db.one(c, "update asset set retired_on = null, retired_how = null, retired_for = null, retired_by = null"
                                " where id = %s and retired_on is not null returning id", id))
