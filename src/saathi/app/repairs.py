"""The panel's repairs: where each one stands, and what may be done about it. Read only."""
from datetime import date
from zoneinfo import ZoneInfo

from agentkit.identity import Caller
from agentkit.storage import db
from saathi.modules import assets, complaints, people, vendors

STEPS = {"open": 1, "refused": 1, "told": 2, "visit": 2, "fixed": 3, "closed": 3}      # reported, with the vendor, fixed
MANY = 200
CLOSED = 20                      # the last ones


def day(d: date) -> str:
    return f"{d.day} {d:%B}"


def reach(firm: vendors.Vendor | None) -> bool:
    """May we write to them, and can we?"""
    return bool(firm and firm.messages_ok and firm.address)


def remind(x: complaints.Complaint, firm: vendors.Vendor | None, today: date) -> str | None:
    """What the button says that writes to the vendor. None while they are due to come, or if we cannot write to them."""
    if not reach(firm) or x.status in ("fixed", "closed", "cancelled") or x.status == "visit" and x.visit_day >= today:
        return None
    return f"Remind {firm.name}" if x.told_at else f"Tell {firm.name}"


def _stands(x: complaints.Complaint, firm: vendors.Vendor | None, today: date) -> str:
    """As in the chat, but a day that has passed is not still to come."""
    if x.status == "open":
        return "no vendor told yet"
    if x.status == "visit" and x.visit_day < today and firm:
        return f"{firm.name} was to come on {day(x.visit_day)}"
    return complaints.progress(x, firm.name if firm else None)


async def zone(c, me: Caller) -> ZoneInfo:
    return ZoneInfo((await db.one(c, "select timezone from tenant where id = %s", me.tenant))["timezone"])


async def everything(c, me: Caller, asset: int | None = None) -> dict:
    """Open ones first come first, closed ones newest first. Staff see their own, and never a price."""
    here, today, boss = await zone(c, me), await db.today(c), me.role == "manager"
    names = {a.id: a.name for a in await assets.everything(c, retired=True)}
    firms = {v.id: v for v in await vendors.everyone(c)}
    who = {p.id: p.name for p in await people.everyone(c)}
    out = {"open": [], "closed": []}
    for x in await complaints.recent(c, me, MANY, asset):
        if x.status == "cancelled":
            continue
        firm, done = firms.get(x.vendor), x.status == "closed"
        by = "you" if x.raised_by == me.id else who.get(x.raised_by, "somebody who has left")
        stands = f"closed on {day(x.closed_at.astimezone(here).date())}" if done else _stands(x, firm, today)
        line = {"id": x.id, "asset": x.asset, "name": names[x.asset], "problem": x.problem, "step": STEPS[x.status], "done": done,
                "text": f"Reported by {by} on {day(x.created_at.astimezone(here).date())}; {stands}.",
                "vendor": firm.name if firm else None, "remind": remind(x, firm, today) if boss else None, "close": boss and not done}
        if boss and done:
            line |= {"amount": None if x.amount is None else float(x.amount), "though_covered": bool(x.covered and x.amount)}
        out["closed" if done else "open"].append(line)
    return {"open": out["open"][::-1], "closed": out["closed"][:CLOSED]}
