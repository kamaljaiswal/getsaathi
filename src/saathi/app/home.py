"""What the panel's first page shows: what needs this person, what is coming, and what changed today. Read only."""
from datetime import date, datetime
from zoneinfo import ZoneInfo

from agentkit import drafts
from agentkit.identity import Caller
from agentkit.storage import db
from saathi.app import assets as lines
from saathi.app.repairs import day, reach, remind
from saathi.modules import assets, complaints, cover, people, stats, vendors

NO_REPLY = 2                     # days until a silent vendor needs a reminder
AHEAD = 90                       # days
MANY = 100


def _count(n: int, thing: str = "day") -> str:
    return f"{n} {thing}{'' if n == 1 else 's'}"


def _when(days: int, d: date) -> str:
    return f"{'Today' if days == 0 else 'Tomorrow' if days == 1 else f'In {days} days'}, {day(d)}"


async def question(c, me: Caller) -> dict | None:
    """The one open question of this person, the same as in their chat."""
    draft = await drafts.current(c, me)
    if not draft:
        return None
    asks = draft.asks
    return {"id": draft.id, "version": draft.version, "text": asks.question if asks else draft.summary,
            "about": draft.data.get("complaint"), "words": bool(asks), "buttons": not asks or asks.no_is_answer}


async def home(c, me: Caller) -> dict:
    zone = ZoneInfo((await db.one(c, "select timezone from tenant where id = %s", me.tenant))["timezone"])
    today, now = await db.today(c), datetime.now(zone)
    names = {a.id: a.name for a in await assets.everything(c, retired=True)}
    firms = {v.id: v for v in await vendors.everyone(c)}
    reports = await complaints.recent(c, me, MANY)
    out = {"day": f"{today:%A}, {day(today)} {today.year}", "hour": now.hour, "question": await question(c, me)}
    if me.role != "manager":
        return out | {"sent": [{"id": x.id, "title": f"{names[x.asset]}: {x.problem}", "status": x.status,
                                "text": complaints.progress(x, firms[x.vendor].name if x.vendor else None)} for x in reports[:20]]}
    who = {p.id: p.name for p in await people.everyone(c)}
    needs = [n for x in reversed(reports) if (n := _need(x, names[x.asset], firms.get(x.vendor), who, today, zone))]
    visits = [(x.visit_day, f"{firms[x.vendor].name} comes{f' at {complaints.hour(x.visit_time)}' if x.visit_time else ''}", f"{names[x.asset]}: {x.problem}", x.asset) for x in reports
              if x.status == "visit" and x.vendor and x.visit_day >= today]
    papers = [(k.ends, f"{names[k.asset]}: {'AMC' if k.kind == 'amc' else k.kind} ends", f"With {firms[k.vendor].name}", k.asset) for k in await cover.ending(c, AHEAD)]
    coming = sorted([*visits, *papers])
    is_today = lambda at: at is not None and at.astimezone(zone).date() == now.date()  # noqa: E731
    changed = [(x.closed_at, f"{names[x.asset]} was closed") for x in reports if is_today(x.closed_at)]
    changed += [(x.told_at, f"{firms[x.vendor].name} was told about {names[x.asset]}") for x in reports if x.vendor and is_today(x.told_at)]
    changed += [(x.created_at, f"{who.get(x.raised_by, 'Somebody')} reported {names[x.asset]}: {x.problem}") for x in reports if is_today(x.created_at)]
    every = await lines.everything(c, me)
    counts = {"assets": len(every), "open": len(await complaints.unfinished(c, me)),
              "ending": sum(a["ending"] for a in every), "uncovered": sum(not a["cover"] for a in every)}
    total = sum(a["total"] for a in every)
    return out | {"counts": counts, "figures": await _figures(c, me, today) | {"total": total}, "needs": needs, "coming": [{"when": _when((d - today).days, d), "title": t, "text": s, "asset": a} for d, t, s, a in coming[:8]],
                  "changed": [{"at": f"{at.astimezone(zone):%H:%M}", "text": t} for at, t in sorted(changed, reverse=True)[:12]]}


async def _figures(c, me: Caller, today: date) -> dict:
    """The same counting as in the chat."""
    found = await stats.everything_repaired(c, me)
    year = [x for x in found if x.closed and x.closed.year == today.year]
    return {"year": today.year, "spent": float(sum(x.amount or 0 for x in year)), "closed": len(year),
            "month": sum((x.reported.year, x.reported.month) == (today.year, today.month) for x in found),
            "most": [{"id": id, "name": name, "n": n, "paid": float(paid)} for id, name, n, paid in stats.most_repaired([x for x in found if x.reported.year == today.year])]}


def _need(x, name: str, firm, who: dict, today: date, zone) -> dict | None:
    """One repair that will not move without a manager, or None. `remind`: we can write to the vendor."""
    vendor = firm.name if firm else ""
    call = "" if reach(firm) or not firm else f" Please call {vendor}: they get no messages from me."
    waited = (today - x.told_at.astimezone(zone).date()).days if x.told_at else 0
    if x.status == "open":
        kind, tone = ("Not sent", "bad") if firm else ("No vendor", "bad")
        text = f"Reported by {who.get(x.raised_by, 'somebody')} on {day(x.created_at.astimezone(zone).date())}."
        text += f" {vendor} has not been told." if reach(firm) else call or " No vendor is chosen for it."
    elif x.status == "told" and waited >= NO_REPLY:
        kind, tone, text = "No reply", "warn", f"{vendor} was told {_count(waited)} ago and has given no day.{call}"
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
