"""What the model may ask about regular service. Code counts the days."""
from datetime import timedelta
from typing import Annotated

from fastmcp import FastMCP
from fastmcp.dependencies import Depends
from pydantic import Field

from agentkit.identity import Caller, caller
from agentkit.storage import db
from agentkit.storage.db import tx
from saathi.modules import assets
from saathi.modules.upkeep import queries
from saathi.modules.upkeep.queries import Plan

router = FastMCP("upkeep", mask_error_details=True)
day = lambda d: f"{d.day} {d:%B %Y}"  # noqa: E731


@router.tool(meta={"roles": ["staff", "manager"], "kind": "read"})
async def due(
    words: Annotated[str, Field(description="The person's own words for one machine, such as 'T3', in English letters. Empty for all of them.")] = "",
    days: Annotated[int, Field(ge=1, le=3650, description="How many days ahead to look. 30 unless the person says.")] = 30,
    me: Caller = Depends(caller),
) -> str:
    """List the regular services that are overdue or due soon, or say when one machine's next service is. For "what is overdue?", "what should I do today?" or "when is its next service?"."""
    async with tx(me.tenant) as c:
        today, everything = await db.today(c), {a.id: a for a in await assets.everything(c)}
        if words.strip():
            found = assets.find(words, list(everything.values()))
            if len(found) != 1:
                return f"More than one fits. {assets.which(found)}" if found else f"I found no {me.manner.thing} called {words}."
            plan = await queries.plan(c, found[0].id)
            return _line(found[0].name, plan, today) if plan else f"{found[0].name} has no regular service on record."
        plans = [p for p in await queries.due(c, today + timedelta(days=days)) if p.asset in everything]
    return "\n".join(_line(everything[p.asset].name, p, today) for p in plans) or f"No regular service is overdue or due in the next {days} days."


def _line(name: str, p: Plan, today) -> str:
    left = (p.due - today).days
    stands = f"overdue by {-left} day{'' if left == -1 else 's'}: it was due on {day(p.due)}" if left < 0 else "due today" if not left else f"due on {day(p.due)}. Days left: {left}"
    last = f" Last done on {day(p.last)}." if p.last else ""
    return f"{name}: regular service, every {p.every} month{'' if p.every == 1 else 's'}, {stands}.{last}"
