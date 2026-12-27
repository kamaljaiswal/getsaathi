"""The panel's repairs: where each one stands, and what may be done about it. Read only."""
from datetime import date, datetime
from zoneinfo import ZoneInfo

from agentkit.identity import Caller
from agentkit.storage import db, outbox
from saathi.modules import assets, complaints, people, vendors

STEPS = {"open": 1, "refused": 1, "told": 2, "visit": 2, "fixed": 3, "closed": 3}      # reported, with the vendor, fixed
MANY = 200
NO_REPLY = 2                     # days until a silent vendor needs a reminder
CLOSED = 20                      # the last ones
WITH_THEM = ("open", "told", "visit", "refused")       # is our message to the vendor still of interest?
WHY = {"131047": "They have not written to Saathi in the last 24 hours, and WhatsApp allows a message only after that. Ask them to write \"hello\" first, or call them.",
       "131026": "WhatsApp cannot reach this number. Please check it.", "number not approved": "This number is not on the approved list."}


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


def sent(got: dict | None, vendor: str, here: ZoneInfo, now: datetime) -> dict | None:
    """What became of our last message to the vendor about this one. Only a real phone tells us that it was delivered or read."""
    if not got or got["error"] == "taken back":         # never meant to arrive
        return None
    at = got["changed_at"].astimezone(here)
    when = f"at {complaints.hour(at.time().replace(second=0, microsecond=0))}" if at.date() == now.astimezone(here).date() else f"on {day(at.date())}"
    if got["state"] == "failed":
        return {"tone": "bad", "text": f"Message to {vendor} was not delivered. {WHY.get(got['error'], 'Please call them.')}"}
    says = {"accepted": f"sent {when}", "delivered": f"delivered {when}", "read": f"read {when}", "unknown": "may not have arrived. Please call them"}
    return {"tone": {"delivered": "good", "read": "good", "unknown": "warn"}.get(got["state"], "grey"),
            "text": f"Message to {vendor}: {says.get(got['state'], 'waiting to be sent')}."}


def need(x, name: str, firm, who: dict, today: date, zone) -> dict | None:
    """One repair that will not move without a manager, or None. `remind`: we can write to the vendor."""
    vendor = firm.name if firm else ""
    call = "" if reach(firm) or not firm else f" Please call {vendor}: they get no messages from me."
    waited = (today - x.told_at.astimezone(zone).date()).days if x.told_at else 0
    if x.status == "open":
        kind, tone = ("Not sent", "bad") if firm else ("No vendor", "bad")
        text = f"Reported by {who.get(x.raised_by, 'somebody')} on {day(x.created_at.astimezone(zone).date())}."
        text += f" {vendor} has not been told." if reach(firm) else call or " No vendor is chosen for it."
    elif x.status == "told" and (x.silent_at or waited >= NO_REPLY):
        ago = f"{waited} days ago" if waited > 1 else "yesterday" if waited else "today"
        kind, tone, text = "No reply", "warn", f"{vendor} was told {ago}{', was reminded' if x.nudged_at else ''} and has given no day.{call}"
    elif x.status == "visit" and x.visit_day < today:
        kind, tone, text = "Day passed", "warn", f"{vendor} was to come on {day(x.visit_day)}. Nobody has told me that it is repaired.{call}"
    elif x.status == "refused":
        kind, tone, text = "Refused", "bad", f"{vendor} said they will not come. Please find somebody else, or ask them again."
    elif x.status == "fixed":
        return {"id": x.id, "kind": "Ready to close", "tone": "good", "title": name, "text": f"It is working again after: {x.problem}.", "remind": None}
    else:
        return None
    return {"id": x.id, "kind": kind, "tone": tone, "title": f"{name}: {x.problem}", "text": text,
            "remind": remind(x, firm, today)}


async def zone(c, me: Caller) -> ZoneInfo:
    return ZoneInfo((await db.one(c, "select timezone from tenant where id = %s", me.tenant))["timezone"])


async def everything(c, me: Caller, asset: int | None = None) -> dict:
    """Open ones first come first, closed ones newest first. Staff see their own, and never a price."""
    here, today, boss = await zone(c, me), await db.today(c), me.role == "manager"
    names = {a.id: a.name for a in await assets.everything(c, retired=True)}
    firms = {v.id: v for v in await vendors.everyone(c)}
    who = {p.id: p.name for p in await people.everyone(c)}
    out = {"open": [], "closed": []}
    written = await outbox.requests(c, me.tenant, "complaint", [v.address for v in firms.values() if v.address]) if boss else {}
    now, can_ask = datetime.now(here), any(map(reach, firms.values()))
    for x in await complaints.recent(c, me, MANY, asset):
        if x.status == "cancelled":
            continue
        firm, done = firms.get(x.vendor), x.status == "closed"
        by = "you" if x.raised_by == me.id else who.get(x.raised_by, "somebody who has left")
        stands = f"closed on {day(x.closed_at.astimezone(here).date())}" if done else _stands(x, firm, today)
        line = {"id": x.id, "asset": x.asset, "name": names[x.asset], "problem": x.problem, "step": STEPS[x.status], "done": done,
                "text": f"{'Urgent. ' if x.urgent and not done else ''}Reported by {by} on {day(x.created_at.astimezone(here).date())}; {stands}.",
                "vendor": firm.name if firm else None, "remind": remind(x, firm, today) if boss else None, "close": boss and not done,
                "sent": sent(written.get(str(x.id)), firm.name, here, now) if firm and x.status in WITH_THEM else None}
        if boss and not done:                            # does it wait for them, or for the vendor?
            wants = need(x, names[x.asset], firm, who, today, here)
            line |= {"need": {"kind": wants["kind"], "tone": wants["tone"]} if wants else None, "ask": can_ask and not firm and x.status == "open"}
        if boss and done:
            line |= {"amount": None if x.amount is None else float(x.amount), "though_covered": bool(x.covered and x.amount)}
        out["closed" if done else "open"].append(line)
    return {"open": out["open"][::-1], "closed": out["closed"][:CLOSED]}
