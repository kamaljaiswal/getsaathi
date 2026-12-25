"""What the model may look up in the admin's own words."""
from typing import Annotated

from fastmcp import FastMCP
from fastmcp.dependencies import Depends
from pydantic import Field

from agentkit.identity import Caller, caller
from agentkit.storage.db import tx
from saathi.modules.guidance import queries

router = FastMCP("guidance", mask_error_details=True)


@router.tool(meta={"roles": ["staff", "manager"], "kind": "read"})
async def search(
    words: Annotated[str, Field(description="The main words of what they want to know, in English.")],
    me: Caller = Depends(caller),
) -> str:
    """Look up how things are done here, in what the admin has written: common questions and documents.

    For what to do, who to call, rules of the place and what a manual says. Answer only from what this gives.
    """
    async with tx(me.tenant) as c:
        common = await queries.answers(c)
        found = await queries.search(c, words[:200])
    wanted = set(words.lower().split())
    lines = [f"Approved answer to \"{a.question}\": {a.answer}" for a in common if wanted & set(a.question.lower().strip("?").split())][:3]
    lines += [f"From the document \"{p['title']}\": {p['body']}" for p in found]
    return "\n".join(lines) or "Nothing is written about that. Say that you do not know, and that they can ask the admin."
