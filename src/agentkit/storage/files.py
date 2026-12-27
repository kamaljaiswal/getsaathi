"""Photos, each kept with the message that brought it."""
from psycopg.types.json import Jsonb

from agentkit.storage import db


async def keep(c, tenant: int, message: str, photo: bytes) -> int:
    row = await db.one(c, "insert into file (tenant, message, photo) values (%s, %s, %s) on conflict (message) do update set message = excluded.message"
                          " returning id", tenant, message, photo)
    return row["id"]


async def of(c, message: str) -> dict | None:
    return await db.one(c, "select id, photo, job, fields from file where message = %s", message)


async def photo(c, id: int) -> bytes | None:
    row = await db.one(c, "select photo from file where id = %s", id)
    return bytes(row["photo"]) if row and row["photo"] else None


async def reading(c, id: int, job: str) -> None:
    await c.execute("update file set job = %s where id = %s", (job, id))


async def was_read(c, id: int, fields: dict) -> None:
    await c.execute("update file set fields = %s where id = %s", (Jsonb(fields), id))


async def empty(c, id: int) -> None:
    """It was of no use to us, so we keep neither it nor what was read from it."""
    await c.execute("update file set photo = null, fields = null where id = %s", (id,))


async def lately(c) -> int:
    """How many came to this place in the last day."""
    return (await db.one(c, "select count(*) as n from file where created_at > now() - interval '1 day'"))["n"]


async def forget_unused(c, used: list[int]) -> None:
    """A photo that nobody agreed to within two days is not kept, nor what was read from it."""
    await c.execute("update file set photo = null, fields = null where created_at < now() - interval '2 days'"
                    " and (photo is not null or fields is not null) and not id = any(%s)", (used,))
