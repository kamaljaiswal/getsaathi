"""What was paid for warranties and AMCs."""
from decimal import Decimal

from agentkit.storage import db


async def paid(c) -> dict[int, dict]:
    """For each paper: whose thing it is, and what was paid for it, or None."""
    return {r["id"]: r for r in await db.rows(c, "select id, asset, cost from contract")}


async def pay(c, contract: int, cost: Decimal | None) -> bool:
    return bool(await db.one(c, "update contract set cost = %s where id = %s returning id", cost, contract))
