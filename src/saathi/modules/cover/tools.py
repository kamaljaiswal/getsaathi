"""What the model may ask about warranties and AMCs. The answer is decided by code; the model only repeats it."""
from typing import Annotated

from fastmcp import FastMCP
from fastmcp.dependencies import Depends
from pydantic import Field

from agentkit.identity import Caller, caller
from agentkit.storage.db import tx
from saathi.modules import assets, vendors
from saathi.modules.cover import queries, rules

router = FastMCP("cover", mask_error_details=True)


@router.tool(meta={"roles": ["staff", "manager"], "kind": "read"})
async def check(
    words: Annotated[str, Field(description="The person's own words for the machine, such as 'T3' or 'the hall one'.")],
    part: Annotated[str, Field(description="The part, only if the person named one. Otherwise empty.")] = "",
    me: Caller = Depends(caller),
) -> str:
    """Say whether one machine is under warranty or AMC, with whom, and until when.

    Use the words the person used, in any language. Leave empty what they did not say. Never guess.
    """
    if not words.strip():
        return "No machine was named."
    async with tx(me.tenant) as c:
        found = assets.find(words, await assets.everything(c))
        if not found:
            return f"I found no machine called {words}."
        if len(found) > 1:
            return f"Several machines match. {assets.which(found)}"
        named = part.strip() or None
        decision = await queries.decide(c, found[0].id, named)
    return f"{found[0].name}: {rules.phrase(decision, named)}"


@router.tool(meta={"roles": ["staff", "manager"], "kind": "read"})
async def due(
    days: Annotated[int, Field(ge=1, le=3650, description="How many days ahead to look. 30 unless the person says.")] = 30,
    me: Caller = Depends(caller),
) -> str:
    """List every warranty and AMC that ends soon. For "what is ending this month?", not for one machine."""
    async with tx(me.tenant) as c:
        ending = await queries.ending(c, days)
        lines = []
        for contract in ending:
            asset, vendor = await assets.get(c, contract.asset), await vendors.get(c, contract.vendor)
            lines.append(f"{asset.name}: {vendor.name}'s {rules.KINDS[contract.kind]} ends on {rules.day(contract.ends, None)}.")
    return "\n".join(lines) or f"No warranty or AMC ends in the next {days} days."
