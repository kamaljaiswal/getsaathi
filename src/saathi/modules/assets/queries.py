"""The things we look after."""
from agentkit.storage import db
from saathi.modules.assets.rules import Asset


async def everything(c, retired: bool = False) -> list[Asset]:
    """What is here now. `retired`: also what has left, for names in old records and so that no tag is given twice."""
    return [_asset(r) for r in await db.rows(c, "select * from asset where %s or retired_on is null order by id", retired)]


async def get(c, id: int) -> Asset:
    row = await db.one(c, "select * from asset where id = %s", id)
    if not row:
        raise LookupError(f"no asset {id}")
    return _asset(row)


async def from_source(c, source: str | None) -> bool:
    """Was something added for this message already? Two managers may both be asked."""
    return bool(source) and await db.one(c, "select 1 as yes from asset where source = %s", source) is not None


def _asset(r: dict) -> Asset:
    return Asset(r["id"], r["tag"], r["name"], r["place"], tuple(r["also_called"]), r["model"])
