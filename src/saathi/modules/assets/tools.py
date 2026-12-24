"""What the model may ask about the things we look after. Each tool says where one is, in plain words."""
from typing import Annotated

from fastmcp import FastMCP
from fastmcp.dependencies import Depends
from pydantic import Field

from agentkit.identity import Caller, caller
from agentkit.storage.db import tx
from saathi.modules.assets import queries, rules

router = FastMCP("assets", mask_error_details=True)


@router.tool(meta={"roles": ["staff", "manager"], "kind": "read"})
async def card(
    words: Annotated[str, Field(description="The person's own words for the machine, such as 'T3' or 'the hall one'.")],
    me: Caller = Depends(caller),
) -> str:
    """Say which machine this is: its full name, tag, place and other names. For "where is it?" or "what is T3?".

    Use the words the person used, in any language. Never guess a machine they did not name.
    """
    async with tx(me.tenant) as c:
        found = rules.find(words, await queries.everything(c)) if words.strip() else []
    if not words.strip():
        return "No machine was named."
    if not found:
        return f"I found no machine called {words}."
    if len(found) > 1:
        return f"Several machines match. {rules.which(found)}"
    [a] = found
    place = f" Place: {a.place}." if a.place else ""
    names = f" Also called: {', '.join(a.also_called)}." if a.also_called else ""
    return f"{a.name}, tag {a.tag}.{place}{names}"
