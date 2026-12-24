"""The things we look after."""
from agentkit.storage import db
from saathi.modules.assets.rules import Asset


async def everything(c) -> list[Asset]:
    return [_asset(r) for r in await db.rows(c, "select * from asset order by id")]


async def get(c, id: int) -> Asset:
    row = await db.one(c, "select * from asset where id = %s", id)
    if not row:
        raise LookupError(f"no asset {id}")
    return _asset(row)


def _asset(r: dict) -> Asset:
    return Asset(r["id"], r["tag"], r["name"], r["place"], tuple(r["also_called"]))
