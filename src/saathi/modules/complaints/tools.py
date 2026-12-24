"""What the model may do about faults: start a report, which a person must agree to, and list the recent ones."""
from datetime import date
from typing import Annotated
from zoneinfo import ZoneInfo

from fastmcp import FastMCP
from fastmcp.dependencies import Depends
from pydantic import Field

from agentkit import drafts
from agentkit.identity import Caller, caller
from agentkit.mcp import policy
from agentkit.mcp.server import DONE
from agentkit.storage.db import one, tx
from saathi.modules import assets, vendors
from saathi.modules.complaints import queries

router = FastMCP("complaints", mask_error_details=True)


def day(d: date) -> str:
    return f"{d.day} {d:%B %Y}"


@router.tool(meta={"roles": ["staff", "manager"], "kind": "draft"})
async def report(
    machine: Annotated[str, Field(description="The person's own words for the machine, such as 'T3' or 'the hall one'. "
                                              "Empty if they named none.")] = "",
    problem: Annotated[str, Field(description="What is wrong, in short simple English. Empty if they did not say, or "
                                              "said only that it is bad.")] = "",
    part: Annotated[str, Field(description="The broken part, only if they named one. Otherwise empty.")] = "",
    me: Caller = Depends(caller),
) -> str:
    """Start a report that one machine is broken or needs repair. Call once for each broken machine.

    Use the words the person used, in any language. Leave empty what they did not say. Never guess.
    Call it even if something is missing: the person is then asked for it. Do not ask them yourself.
    """
    data = {"words": machine.strip(), "problem": problem.strip(), "part": part.strip(), "said": me.said}
    async with tx(me.tenant) as c:
        await drafts.start(c, me, "complaints.report", data, policy.nth.get())
    return DONE


def progress(x: queries.Complaint, vendor: str | None) -> str:
    """Where the repair stands."""
    who = vendor or "the vendor"
    if x.status == "visit" and x.visit_day:
        return f"{who} comes on {day(x.visit_day)}"
    return {"open": "reported, no vendor told yet", "told": f"{who} was told, no day given yet",
            "refused": f"{who} refused", "fixed": "fixed, not yet closed"}.get(x.status, x.status)


@router.tool(meta={"roles": ["staff", "manager"], "kind": "read"})
async def mine(me: Caller = Depends(caller)) -> str:
    """List the recent fault reports this person may see, newest first, and where each stands.

    For "what happened to my complaint?" or "when are they coming?".
    """
    async with tx(me.tenant) as c:
        here = ZoneInfo((await one(c, "select timezone from tenant where id = %s", me.tenant))["timezone"])
        lines = []
        for x in await queries.recent(c, me):
            asset = await assets.get(c, x.asset)
            vendor = await vendors.get(c, x.vendor) if x.vendor else None
            line = f"{asset.name}: {x.problem}. Reported {day(x.created_at.astimezone(here))}; {progress(x, vendor and vendor.name)}."
            if me.role == "manager" and x.amount is not None:
                line += f" Cost: Rs {x.amount:,.2f}."
            lines.append(line)
    return "\n".join(lines) or "There are no fault reports to show."
