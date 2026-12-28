"""What the model may ask about the things we look after. Each tool says where one is, in plain words."""
from typing import Annotated

from fastmcp import FastMCP
from fastmcp.dependencies import Depends
from pydantic import Field

from agentkit import drafts
from agentkit.identity import Caller, caller
from agentkit.mcp import policy
from agentkit.mcp.server import DONE, aside
from agentkit.storage.db import tx
from saathi.modules import people
from saathi.modules.assets import buying, leaving, profile, queries, rules, saying
from saathi.modules.assets.register import on_record, tidy

router = FastMCP("assets", mask_error_details=True)
MOST = 40                          # in one chat message


@router.tool(meta={"roles": ["staff", "manager"], "kind": "read"})
async def card(
    words: Annotated[str, Field(description="The person's own words for the machine, such as 'T3' or 'the hall one', in English letters.")],
    me: Caller = Depends(caller),
) -> str:
    """Say which machine this is: its full name, tag, place, kind, keeper and other names. For "where is it?", "who keeps it?" or "what is T3?".

    Use the words the person used, in any language. Never guess a machine they did not name.
    """
    async with tx(me.tenant) as c:
        gone = await leaving.gone(c, words)
        found = rules.find(words, await queries.everything(c)) if words.strip() and not gone else []
        kept = (await profile.profiles(c))[found[0].id] if len(found) == 1 else None
        keeper = next((p.name for p in await people.everyone(c) if kept and p.id == kept.keeper), None)
        plate = (await buying.all_bought(c))[found[0].id] if len(found) == 1 else None
    if not words.strip():
        return f"No {me.manner.thing} was named."
    if not found:
        return gone or f"I found no {me.manner.thing} called {words}."
    if len(found) > 1:
        return f"More than one fits. {saying.which(found)}"
    [a] = found
    place = f" Place: {a.place}." if a.place else ""
    names = f" Also called: {', '.join(a.also_called)}." if a.also_called else ""
    kind = f" Kind: {kept.category}." if kept.category else ""
    made = "".join(f" {k}: {plate[f]}." for k, f in (("Model", "model"), ("Serial number", "serial")) if plate[f])
    return f"{a.name}, ID {a.tag}.{place}{kind}{f' Kept by: {keeper}.' if keeper else ''}{made}{names}"


@router.tool(name="list", meta={"roles": ["staff", "manager"], "kind": "read"})
async def every(me: Caller = Depends(caller)) -> str:
    """List every thing that this place has on record. For "show all", "list the items" or "what do we have?"."""
    async with tx(me.tenant) as c:
        found = await queries.everything(c)
        kinds = {id: p.category or "Other" for id, p in (await profile.profiles(c)).items()}
    line = lambda a: f"{a.name} ({a.tag}){f', {a.place}' if a.place else ''}"  # noqa: E731
    shown = found[:MOST]
    groups = list(dict.fromkeys(kinds[a.id] for a in shown))
    lines = [x for g in groups for x in (f"{g}:", *(line(a) for a in shown if kinds[a.id] == g))] if len(groups) > 1 else [line(a) for a in shown]
    more = f"\nAnd {len(found) - MOST} more: the panel's Assets page shows all." if len(found) > MOST else ""
    return f"{len(found)} on record:\n" + "\n".join(lines) + more if found else "Nothing is on record yet."


@router.tool(meta={"roles": ["staff", "manager"], "kind": "draft"})
async def register(
    name: Annotated[str, Field(description="What it is, in short simple English, such as 'exercise cycle' or 'generator'. Empty if they did not say.")] = "",
    place: Annotated[str, Field(description="Where it is kept, in short simple English, such as 'near the window'. Only if they said it themselves: it is not needed.")] = "",
    me: Caller = Depends(caller),
) -> str:
    """Start to add one new thing that this place now has, or give more details of the one being added. Call once for each new thing.

    Only for a thing that is already here. Not for one that they need, want, ask for or are going to buy.
    Leave empty what they did not say. Never guess. Call it even if something is missing: the person is then asked for it.
    """
    data = {k: v for k, v in (("name", tidy(name)), ("place", tidy(place))) if v}
    async with tx(me.tenant) as c:
        here = on_record(data.get("name", ""), me.said, await queries.everything(c))
        if here:
            return aside(f"Nothing was added: {' and '.join(a.name for a in here[:3])} is on record already. If they tell of its warranty or AMC, save that instead.")

        def same(was: dict) -> bool:
            """More about the one being added. Two alike in one message are two, unless a paper named it first."""
            one, other = set(data.get("name", "").lower().split()), set(was.get("name", "").lower().split())
            return (was["turn"] != me.turn or bool(was.get("unlisted"))) and (one <= other or other <= one)
        if not await drafts.fill(c, me, "assets.register", data, same):
            await drafts.start(c, me, "assets.register", data, policy.nth.get())
    return DONE
