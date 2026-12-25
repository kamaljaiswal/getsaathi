"""Total cost of ownership: what a thing cost to buy, to cover and to repair. Only of what is on record."""
from decimal import Decimal

from agentkit.identity import Caller
from saathi.modules import assets, cover
from saathi.modules.complaints import queries


async def ownership(c, me: Caller) -> dict[int, dict]:
    """For managers only. `bought_for` None: nobody has said the price, so the total is without it."""
    if me.role != "manager":
        return {}
    bought, papers, repairs = await assets.all_bought(c), await cover.paid(c), await queries.spent(c, me)
    out = {}
    for id, b in bought.items():
        covers = sum((p["cost"] or Decimal(0) for p in papers.values() if p["asset"] == id), Decimal(0))
        repaired = repairs.get(id, Decimal(0))
        out[id] = b | {"bought_for": b["price"], "cover_cost": covers, "repair_cost": repaired,
                       "total": (b["price"] or Decimal(0)) + covers + repaired}
    return out
