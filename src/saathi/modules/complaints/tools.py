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
from agentkit.mcp.server import DONE, aside
from agentkit.storage.db import one as first, tx
from saathi.modules import assets, vendors
from saathi.modules.complaints import cancel, days, money, queries, repair, rules
from saathi.modules.complaints.ownership import ownership

router = FastMCP("complaints", mask_error_details=True)
COSTS = 20                       # in one answer
MOST = 30                        # reports in one answer


def day(d: date) -> str:
    return f"{d.day} {d:%B %Y}"


@router.tool(meta={"roles": ["staff", "manager"], "kind": "draft"})
async def report(
    machine: Annotated[str, Field(description="The person's own words for the machine, such as 'T3' or 'the hall one'. "
                                              "Always in English letters, also if they wrote in another script. Empty if they named none.")] = "",
    problem: Annotated[str, Field(description="What is wrong, in short simple English. Empty if they did not say, or "
                                              "said only that it is bad.")] = "",
    part: Annotated[str, Field(description="The broken part, only if they named one. Otherwise empty.")] = "",
    me: Caller = Depends(caller),
) -> str:
    """Start a report that one machine is broken or needs repair. Call once for each broken machine.

    Use the words the person used, in any language. Leave empty what they did not say. Never guess.
    Call it even if something is missing: the person is then asked for it. Do not ask them yourself.
    """
    if not machine.strip() and not problem.strip() and drafts.asking(me.said):
        return "Nothing is reported, for they asked a question. Look it up with complaints_mine and answer it."
    data = {"words": machine.strip(), "problem": problem.strip(), "part": part.strip(), "said": me.said}
    if rules.urgent(me.said):
        data["urgent"] = True
    async with tx(me.tenant) as c:
        if gone := await assets.gone(c, machine):
            return f"Nothing was reported. {gone}"
        everything = await assets.everything(c)
        meant, named = ({a.id for a in assets.find(w, everything)} for w in (machine, me.said))
        if meant and named and not meant & named and meant <= set(await queries.broken(c)):      # the model took it from what it knows is open
            return aside("That one is reported already, and their message is about another. Report only the one they name.")
        if "urgent" in data and len(one := meant | named) == 1 and (rules.vague(problem) or rules.MARK.search(me.said)):
            if there := [x for x in await queries.open_on(c, *one) if x.status != "fixed"]:      # one that is reported cannot wait
                x = there[0]
                if me.role == "manager":
                    await drafts.start(c, me, "complaints.ask", {"asset": x.asset, "words": machine.strip(), "urgent": True}, policy.nth.get())
                    return DONE
                data |= {"asset": x.asset, "problem": x.problem, "told": True}
        if rules.STILL.search(me.said) and not named:
            theirs = [x for x in await queries.unfinished(c, me) if me.id in (x.raised_by, *x.also)]
            if len(theirs) == 1:                         # "it is still not working": they have only one that it can be
                data |= {"asset": theirs[0].asset, "problem": theirs[0].problem, "told": True}
        await drafts.start(c, me, "complaints.report", data, policy.nth.get())
    return DONE


@router.tool(meta={"roles": ["staff", "manager"], "kind": "draft"})
async def fix(
    machine: Annotated[str, Field(description="The person's own words for the machine that works again, in English letters. Empty if they named none.")] = "",
    charged: Annotated[str, Field(description="Their own words about what the repair cost, also if they did it themselves, such as 'for 200'. Empty if they said nothing about money.")] = "",
    me: Caller = Depends(caller),
) -> str:
    """Start to close a complaint: the person says that a machine works again, was repaired or is fixed.

    Not for a question about a repair. They are asked to agree after your call. Do not ask them yourself.
    """
    data = {"words": machine.strip(), "said": me.said}
    cost = money.amount(charged) if me.role == "manager" and charged.strip() and charged.strip().lower() in me.said.lower() else None
    async with tx(me.tenant) as c:
        fit = {x.id for x in await repair.candidates(c, me, data)}
        if not fit:
            return "There is no open complaint for that. Nothing was changed."
        open_now = await drafts.current(c, me)
        if open_now and open_now.action in ("complaints.close", "complaints.fix") and fit == {open_now.data.get("complaint")}:
            return DONE                                  # we are asking about this very one
        data |= {"complaint": next(iter(fit))} if len(fit) == 1 else {}
        await drafts.start(c, me, "complaints.close" if me.role == "manager" else "complaints.fix",
                           data | ({"amount": cost} if cost is not None else {}), policy.nth.get())
    return DONE


@router.tool(name="cancel", meta={"roles": ["staff", "manager"], "kind": "draft"})
async def take_back(
    machine: Annotated[str, Field(description="The person's own words for the machine, in English letters. Empty if they named none.")] = "",
    me: Caller = Depends(caller),
) -> str:
    """Start to cancel a report that is not needed any more, or was a mistake: "cancel my complaint", "withdraw it", "it was a mistake".

    Not when the machine works again or was repaired: that is complaints_fix. They are asked to agree after your call.
    """
    data = {"words": machine.strip(), "said": me.said}
    async with tx(me.tenant) as c:
        if not await cancel.Cancel().fits(c, me, data):
            return "There is no open report of theirs for that. Nothing was changed."
        await drafts.start(c, me, "complaints.cancel", data, policy.nth.get())
    return DONE


@router.tool(meta={"roles": ["manager"], "kind": "draft"})
async def ask(
    machine: Annotated[str, Field(description="The person's own words for the machine, in English letters. Empty if they named none.")] = "",
    vendor: Annotated[str, Field(description="The vendor's name, only if they named one.")] = "",
    note: Annotated[str, Field(description="What else they want the vendor to hear, in short simple English, as they said it. Otherwise empty.")] = "",
    me: Caller = Depends(caller),
) -> str:
    """Start to ask a vendor to repair a fault that is already reported: "tell them", "ping them", "ask them to fix it".

    Also when there is no warranty or AMC. They see the whole message and agree before anything is sent.
    Not for a new fault, and not for asking the price of a renewal alone.
    """
    data = {"words": machine.strip(), "vendor": vendor.strip(), "note": note.strip()[:200], "said": me.said[:400]} | ({"urgent": True} if rules.urgent(me.said) else {})
    async with tx(me.tenant) as c:
        meant = {a.id for a in assets.find(machine, await assets.everything(c))} if machine.strip() else set()
        firm = vendors.named(vendor, await vendors.everyone(c)) if vendor.strip() else None
        if firm and not assets.find(me.said, await assets.everything(c)):      # "they have not replied, follow up": what they have to do, not what was last talked of
            with_them = {x.asset for x in await queries.waiting(c, firm.id)}
            if with_them and not meant & with_them:
                meant, data["words"] = with_them, ""
                data |= {"asset": next(iter(with_them))} if len(with_them) == 1 else {}

        def same(was: dict) -> bool:
            return bool(was.get("firm")) and (not meant or meant == {was.get("asset")}) and (not vendor.strip() or bool(firm) and firm.id == was["firm"])
        now = await drafts.current(c, me)
        if now and now.action == "complaints.ask" and now.turn != me.turn and same(now.data):
            new = {k: data[k] for k in ("note", "said")} if set(drafts.split(note)) <= set(drafts.split(me.said)) else {}      # their words, not our own message
            await drafts.fill(c, me, "complaints.ask", new, same)
            return DONE                                  # the question about it is open: it is shown again, not put twice
        await drafts.start(c, me, "complaints.ask", {k: v for k, v in data.items() if v}, policy.nth.get())
    return DONE


def progress(x: queries.Complaint, vendor: str | None) -> str:
    """Where the repair stands."""
    who = vendor or "the vendor"
    if x.status == "visit" and x.visit_day:
        return f"{who} comes on {day(x.visit_day)}{f' at {days.hour(x.visit_time)}' if x.visit_time else ''}"
    return {"open": "reported, no vendor told yet", "told": f"{who} was told, no day given yet",
            "refused": f"{who} refused", "fixed": "fixed, not yet closed"}.get(x.status, x.status)


@router.tool(meta={"roles": ["staff", "manager"], "kind": "read"})
async def mine(me: Caller = Depends(caller)) -> str:
    """List the fault reports this person may see, newest first, and where each stands: the recent ones, and all that are still open.

    For "what happened to my complaint?" or "when are they coming?".
    """
    async with tx(me.tenant) as c:
        here = ZoneInfo((await first(c, "select timezone from tenant where id = %s", me.tenant))["timezone"])
        lines = []
        found = await queries.recent(c, me)
        for x in found[:MOST]:
            asset = await assets.get(c, x.asset)
            vendor = await vendors.get(c, x.vendor) if x.vendor else None
            line = f"{asset.name}: {x.problem}.{' Urgent.' if x.urgent else ''} Reported {day(x.created_at.astimezone(here))}; {progress(x, vendor and vendor.name)}."
            if me.role == "manager" and x.amount is not None:
                line += f" Cost: {money.say(x.amount)}."
            elif me.role == "manager" and x.quote is not None and x.status in ("told", "visit"):
                line += f" The vendor asks {money.say(x.quote)}: {'not answered yet' if x.quote_ok is None else 'you agreed' if x.quote_ok else 'not agreed'}."
            lines.append(line)
        if left := found[MOST:]:
            lines.append(f"{len(left)} older open reports are not listed here. The Repairs page shows them.")
    return "\n".join(lines) or "There are no fault reports to show."


@router.tool(meta={"roles": ["manager"], "kind": "read"})
async def cost(
    machine: Annotated[str, Field(description="The person's own words for the machine, in English letters. Empty for all of them.")] = "",
    me: Caller = Depends(caller),
) -> str:
    """Say what a thing has cost: purchase price, warranty and AMC cost, repairs, and the total. For "what has it cost us?"."""
    async with tx(me.tenant) as c:
        everything = await assets.everything(c)
        found = assets.find(machine, everything) if machine.strip() else everything
        if not found:
            return f"I found no {me.manner.thing} called {machine}."
        owned = await ownership(c, me)
    lines, all_of_it = [], sum((owned[a.id]["total"] for a in found), 0)
    if len(found) > 1:
        lines.append(f"All {len(found)} together: Rs {all_of_it:,.0f}. The dearest first:")
    for a in sorted(found, key=lambda a: -owned[a.id]["total"])[:COSTS]:
        m = owned[a.id]
        price = "price not recorded" if m["price"] is None else f"bought for Rs {m['price']:,.0f}" + (f" on {day(m['bought'])}" if m["bought"] else "")
        bill = f", bill {m['invoice']}" if m["invoice"] else ""
        lines.append(f"{a.name}: {price}{bill}; paid for warranty or AMC: Rs {m['cover_cost']:,.0f}; paid for repairs: Rs {m['repair_cost']:,.0f}; total Rs {m['total']:,.0f}.")
    if len(found) > COSTS:
        lines.append(f"And {len(found) - COSTS} more, on the Assets page.")
    return "\n".join(lines) + "\nThis is only the money on record. Rs 0 means that none is recorded: never say that nobody charged, or that there is no warranty, AMC or repair."
