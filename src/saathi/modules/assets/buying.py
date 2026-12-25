"""What we paid for a thing, and its bill. For admins only: whoever calls has checked that."""
from datetime import date
from decimal import Decimal

from agentkit.storage import db


async def all_bought(c) -> dict[int, dict]:
    found = await db.rows(c, "select id, bought, price, seller, invoice, invoice_file, model, serial from asset")
    return {r.pop("id"): r for r in found}


async def buy(c, id: int, bought: date | None, price: Decimal | None, seller: str | None, invoice: str | None,
              model: str | None = None, serial: str | None = None) -> bool:
    return bool(await db.one(c, "update asset set bought = %s, price = %s, seller = %s, invoice = %s, model = %s, serial = %s where id = %s returning id",
                             bought, price, seller, invoice, model, serial, id))


async def plate(c, id: int, model: str | None, serial: str | None) -> None:
    """The model and serial number from a paper, where we have none yet: what is on record stays."""
    await c.execute("update asset set model = coalesce(nullif(model, ''), %s), serial = coalesce(nullif(serial, ''), %s) where id = %s",
                    (model or None, serial or None, id))


async def bill(c, id: int, file: int) -> bool:
    return bool(await db.one(c, "update asset set invoice_file = %s where id = %s returning id", file, id))


async def pictures(c) -> dict[int, str]:
    return {r["id"]: r["photo"] for r in await db.rows(c, "select id, photo from asset where photo is not null")}
