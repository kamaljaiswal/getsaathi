"""The checks and their lines. Whoever calls has checked who may do it."""
from dataclasses import dataclass, fields
from datetime import datetime

from agentkit.identity import Caller
from agentkit.storage import db
from saathi.modules import assets, people

FOUND = ("here", "moved", "missing", "damaged")


@dataclass(frozen=True)
class Round:
    id: int
    place: str | None
    category: str | None
    started_by: int
    started_at: datetime
    ended_at: datetime | None


@dataclass(frozen=True)
class Line:
    round: int
    asset: int
    tag: str
    name: str
    place: str | None
    category: str | None
    keeper: str | None
    found: str | None
    note: str | None
    seen_by: int | None
    seen_at: datetime | None
    settled_by: int | None
    settled_at: datetime | None


def _made(kind, row: dict):
    return kind(**{f.name: row[f.name] for f in fields(kind)})


async def begin(c, me: Caller, place: str | None, category: str | None) -> int:
    """Start one, and keep what the record says now. 0: nothing fits what was chosen. A second open one is refused by the table."""
    kept, names = await assets.profiles(c), {p.id: p.name for p in await people.everyone(c)}
    chosen = [a for a in await assets.everything(c)
              if (place is None or a.place == place) and (category is None or kept[a.id].category == category)]
    if not chosen:
        return 0
    id = (await db.one(c, "insert into asset_check (tenant, place, category, started_by) values (%s, %s, %s, %s) returning id",
                       me.tenant, place, category, me.id))["id"]
    for a in chosen:
        await c.execute("insert into check_line (tenant, round, asset, tag, name, place, category, keeper) values (%s,%s,%s,%s,%s,%s,%s,%s)",
                        (me.tenant, id, a.id, a.tag, a.name, a.place, kept[a.id].category, names.get(kept[a.id].keeper)))
    return id


async def running(c) -> Round | None:
    row = await db.one(c, "select * from asset_check where ended_at is null")
    return _made(Round, row) if row else None


async def get(c, id: int) -> Round | None:
    row = await db.one(c, "select * from asset_check where id = %s", id)
    return _made(Round, row) if row else None


async def recent(c, most: int = 10) -> list[Round]:
    """Those that are finished, the last one first."""
    return [_made(Round, r) for r in await db.rows(c, "select * from asset_check where ended_at is not null order by id desc limit %s", most)]


async def lines(c, id: int) -> list[Line]:
    return [_made(Line, r) for r in await db.rows(c, "select * from check_line where round = %s order by asset", id)]


async def line(c, id: int, asset: int) -> Line | None:
    """One line, held until this is saved, so that two people do not answer it at once."""
    row = await db.one(c, "select * from check_line where round = %s and asset = %s for update", id, asset)
    return _made(Line, row) if row else None


async def mark(c, me: Caller, id: int, asset: int, found: str, note: str | None) -> bool:
    """What was found. The last word counts, until the check is finished or an admin has put it right."""
    open_now = await db.one(c, "select id from asset_check where id = %s and ended_at is null for update", id)
    return bool(open_now and await db.one(
        c, "update check_line set found = %s, note = %s, seen_by = %s, seen_at = now()"
           " where round = %s and asset = %s and settled_at is null returning id", found, note, me.id, id, asset))


async def settle(c, me: Caller, id: int, asset: int) -> bool:
    return bool(await db.one(c, "update check_line set settled_by = %s, settled_at = now() where round = %s and asset = %s"
                                " and found in ('moved', 'missing') and settled_at is null returning id", me.id, id, asset))


async def end(c, id: int) -> bool:
    return bool(await db.one(c, "update asset_check set ended_at = now() where id = %s and ended_at is null returning id", id))


async def latest(c) -> dict[int, Line]:
    """For each thing, the last time that somebody looked."""
    found = await db.rows(c, "select distinct on (asset) * from check_line where found is not null order by asset, seen_at desc, id desc")
    return {r["asset"]: _made(Line, r) for r in found}


async def of(c, asset: int, most: int = 5) -> list[Line]:
    return [_made(Line, r) for r in await db.rows(
        c, "select * from check_line where asset = %s and found is not null order by seen_at desc, id desc limit %s", asset, most)]
