"""What the model may ask about warranties and AMCs. The answer is decided by code; the model only repeats it."""
from typing import Annotated

from fastmcp import FastMCP
from fastmcp.dependencies import Depends
from pydantic import Field

from agentkit import drafts
from agentkit.identity import Caller, caller
from agentkit.mcp import policy
from agentkit.mcp.server import DONE
from agentkit.storage import db
from agentkit.storage.db import tx
from saathi.modules import assets, vendors
from saathi.modules.cover import queries, rules
from saathi.modules.cover.record import leaves_out, one_paper
from saathi.modules.cover.renew import is_renewed

router = FastMCP("cover", mask_error_details=True)


@router.tool(meta={"roles": ["staff", "manager"], "kind": "read"})
async def check(
    words: Annotated[str, Field(description="The person's own words for the machine, such as 'T3' or 'the hall one', in English letters.")],
    part: Annotated[str, Field(description="The part, only if the person named one. Otherwise empty.")] = "",
    me: Caller = Depends(caller),
) -> str:
    """Say whether one machine is under warranty or AMC, with whom, and until when.

    Use the words the person used, in any language. Leave empty what they did not say. Never guess.
    """
    if not words.strip():
        return f"No {me.manner.thing} was named."
    async with tx(me.tenant) as c:
        if gone := await assets.gone(c, words):
            return gone
        found = assets.find(words, await assets.everything(c))
        if not found:
            return f"I found no {me.manner.thing} called {words}."
        if len(found) > 1:
            return f"More than one fits. {assets.which(found)}"
        named = part.strip() or None
        decision = await queries.decide(c, found[0].id, named)
    k = decision.contract                                # counted here, so that the model never counts days itself
    left = f" Days left on it: {(k.ends - decision.today).days}." if k and decision.today else ""
    return f"{found[0].name}: {rules.phrase(decision, named)}{left}"


@router.tool(meta={"roles": ["staff", "manager"], "kind": "read"})
async def due(
    days: Annotated[int, Field(ge=1, le=3650, description="How many days ahead to look. 30 unless the person says.")] = 30,
    me: Caller = Depends(caller),
) -> str:
    """List every warranty and AMC that ends soon. For "what is ending this month?", not for one machine."""
    async with tx(me.tenant) as c:
        ending, today = await queries.ending(c, days), await db.today(c)
        lines = []
        for contract in ending:
            asset, vendor = await assets.get(c, contract.asset), await vendors.get(c, contract.vendor)
            lines.append(f"{asset.name}: {vendor.name}'s {rules.KINDS[contract.kind]} ends on {rules.day(contract.ends, None)}. Days left on it: {(contract.ends - today).days}.")
    return "\n".join(lines) or f"No warranty or AMC ends in the next {days} days."


@router.tool(name="vendors", meta={"roles": ["staff", "manager"], "kind": "read"})
async def firms(me: Caller = Depends(caller)) -> str:
    """List the vendors, what each one covers now, and whether Saathi can write to them. For "who are our vendors?", "who repairs the AC?", "whom can I ask?" or a vendor's phone number."""
    async with tx(me.tenant) as c:
        everything = {a.id: a.name for a in await assets.everything(c)}
        now, lines = await queries.ending(c, 3650), []
        for v in await vendors.everyone(c):
            has = "; ".join(f"{everything[k.asset]} ({rules.KINDS[k.kind]} until {rules.day(k.ends, None)})" for k in now if k.vendor == v.id and k.asset in everything)
            lines.append(f"{v.name}: {f'covers {has}' if has else 'covers nothing now'}. {'Gets messages from Saathi.' if v.messages_ok and v.address else 'Has to be called: Saathi cannot write to them.'}")
    if lines:
        lines.append(f"You are never told a phone number. {'To see one, they write only: the number of, and the name of the vendor.' if me.role == 'manager' else 'Only an admin can see one.'}")
    return "\n".join(lines) or "No vendor is on record yet."


@router.tool(meta={"roles": ["manager"], "kind": "draft"})
async def renew(
    words: Annotated[str, Field(description="The person's own words for the machine, such as 'T3' or 'the hall one', in English letters.")],
    me: Caller = Depends(caller),
) -> str:
    """Start to ask the vendor for a price to renew a warranty or an AMC that is still to be renewed. They agree before anything is sent.

    Not for one that is renewed already: that is saved with cover_record.
    """
    async with tx(me.tenant) as c:
        found = assets.find(words, await assets.everything(c)) if words.strip() else []
        if len(found) != 1:
            return assets.which(found) if found else f"Which {me.manner.thing} is it for?"
        today = await db.today(c)
        paper = next((k for k in await queries.papers(c, found[0].id) if k.ends >= today and k.covers_rest is not False), None)
        if not paper:
            return f"{found[0].name} has no warranty or AMC in force, so there is nothing to renew."
        await drafts.start(c, me, "cover.renew", {"contract": paper.id}, policy.nth.get())
    return DONE


@router.tool(meta={"roles": ["staff", "manager"], "kind": "draft"})
async def record(
    thing: Annotated[str, Field(description="What it is for, in the person's own words, such as 'T3' or 'the generator', in English letters. Empty if they did not say.")] = "",
    kind: Annotated[str, Field(description="'warranty' or 'amc'. Empty if they did not say which.")] = "",
    vendor: Annotated[str, Field(description="The company that gives it, by name only. Empty if they named none.")] = "",
    until: Annotated[str, Field(description="Until when, or for how long, in English as they said it: '31 March 2027' or '1 year'. Never work out a date yourself. Empty if not said.")] = "",
    since: Annotated[str, Field(description="From when, only if they said so. Otherwise empty.")] = "",
    left_out: Annotated[str, Field(description="Parts that it does not cover, such as 'belt'. 'nothing' only if they said that everything is covered. Otherwise empty.")] = "",
    place: Annotated[str, Field(description="Where the thing is kept, in English. Only if they were asked for it about a photo of a paper. Otherwise empty.")] = "",
    me: Caller = Depends(caller),
) -> str:
    """Start to save a warranty or an AMC that somebody has for a thing, or a renewed one, or give more details of the one being saved.

    Not for a question about a warranty. Leave empty what they did not say. Never guess. The person is asked for what is missing.
    """
    given = {"thing": thing, "kind": kind, "vendor": vendor, "until": until, "since": since, "left_out": left_out, "place": place}
    given["left_out"] = leaves_out(left_out) or ""        # unclear words are asked about, not saved
    data = {k: " ".join(v.split())[:80] for k, v in given.items() if v.strip()}
    async with tx(me.tenant) as c:
        if gone := await assets.gone(c, thing):
            return f"Nothing was saved. {gone}"
        everything, today = await assets.everything(c), await db.today(c)
        meant = {a.id for a in assets.find(thing, everything)}

        def same(was: dict) -> bool:
            before = {was["asset"]} if was.get("asset") else {a.id for a in assets.find(was.get("thing", ""), everything)}
            alike = thing.lower() == was.get("thing", "").lower() if thing and not meant else not meant or not before or bool(meant & before)
            if was["turn"] != me.turn:
                return alike
            sure = not thing or not was.get("thing") or len(meant) == 1 and before == meant or not meant and not before
            return alike and sure and one_paper(was, data, today)       # the model may call this twice for one paper
        if await drafts.fill(c, me, "cover.record", data, lambda was: bool(was.get("file")) and not was.get("asset") and was["turn"] != me.turn):
            return DONE                                  # it answers what we asked about their photo
        if thing and not meant and me.role in ("staff", "manager"):
            named = set(thing.lower().split())           # new to us: add it first. The agent may have begun that already
            if not await drafts.fill(c, me, "assets.register", {}, lambda was: bool(named & set(was.get("name", "").lower().split()))):
                await drafts.start(c, me, "assets.register", {"name": thing, "unlisted": True}, policy.nth.get())
        if not await drafts.fill(c, me, "cover.record", data, same):
            await drafts.start(c, me, "cover.record", data, policy.nth.get())
            await is_renewed(c, me)
    return DONE
