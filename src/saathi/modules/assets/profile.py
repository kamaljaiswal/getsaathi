"""What an admin says about a thing: its name, place, kind and keeper."""
from dataclasses import dataclass

from agentkit.storage import db


@dataclass(frozen=True)
class Profile:
    category: str | None         # in the place's own words: there is no list in the code
    keeper: int | None           # a person of the place


async def profiles(c) -> dict[int, Profile]:
    return {r["id"]: Profile(r["category"], r["keeper"]) for r in await db.rows(c, "select id, category, keeper from asset")}


async def describe(c, id: int, name: str, place: str | None, category: str | None, keeper: int | None) -> bool:
    return bool(await db.one(c, "update asset set name = %s, place = %s, category = %s, keeper = %s where id = %s returning id",
                             name, place, category, keeper, id))


async def move(c, id: int, place: str) -> None:
    await c.execute("update asset set place = %s where id = %s", (place, id))
