"""What the model may start when somebody says that a thing has left."""
from typing import Annotated

from fastmcp import FastMCP
from fastmcp.dependencies import Depends
from pydantic import Field

from agentkit import drafts
from agentkit.identity import Caller, caller
from agentkit.mcp import policy
from agentkit.mcp.server import DONE
from agentkit.storage.db import tx
from saathi.modules import assets, complaints
from saathi.modules.retire.action import how_of

router = FastMCP("retire", mask_error_details=True)


@router.tool(meta={"roles": ["manager"], "kind": "draft"})
async def thing(
    words: Annotated[str, Field(description="The person's own words for the thing, in English letters. Empty if they named none.")] = "",
    how: Annotated[str, Field(description="'sold', 'scrapped', 'given away' or 'lost'. Empty if they did not say what happened.")] = "",
    amount: Annotated[str, Field(description="Their own words about what a buyer paid. Empty if they said nothing about money.")] = "",
    me: Caller = Depends(caller),
) -> str:
    """Start to take a thing off the list for good, because it has left: it was sold, scrapped, given away, lost or stolen.

    Not for a thing that is broken, and not for one that only moved. Its history is kept. They are asked for what is missing, and to agree.
    """
    paid = complaints.cost_from(amount) if amount.strip() and amount.strip().lower() in me.said.lower() else None
    data = {k: v for k, v in (("words", words.strip()), ("how", how_of(how)), ("amount", paid)) if v}
    async with tx(me.tenant) as c:
        everything = await assets.everything(c)
        meant = {a.id for a in assets.find(words, everything)} if words.strip() else set()

        def same(was: dict) -> bool:
            before = {was["asset"]} if was.get("asset") else {a.id for a in assets.find(was.get("words", ""), everything)}
            return was["turn"] != me.turn and (not meant or not before or bool(meant & before))
        if not await drafts.fill(c, me, "retire.thing", data, same):
            return await drafts.start(c, me, "retire.thing", data, policy.nth.get()) or DONE
    return DONE
