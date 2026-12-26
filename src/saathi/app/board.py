"""What a manager sees at a glance: each thing we look after, its paper, and its repair. Read only."""
from datetime import date, datetime, timedelta, timezone

from agentkit.identity import Caller
from agentkit.storage import db
from saathi.modules import assets, complaints, cover, people, vendors

SOON = 30


def day(d: date) -> str:
    return f"{d.day} {d:%b %Y}"


async def board(c, manager: Caller) -> dict:
    today = await db.today(c)
    everything = await assets.everything(c)
    reports = await complaints.recent(c, manager, 50)
    names = {a.id: a.name for a in await assets.everything(c, retired=True)}
    firms = {v.id: v.name for v in await vendors.everyone(c)}
    open_now = {x.asset: x for x in reversed(reports) if x.status not in ("closed", "cancelled")}      # the newest of each
    things = []
    for a in everything:
        paper = (await cover.decide(c, a.id, None)).contract
        broken = open_now.get(a.id)
        things.append({
            "name": a.name, "tag": a.tag, "place": a.place or "",
            "cover": f"{firms[paper.vendor]} {'AMC' if paper.kind == 'amc' else paper.kind}" if paper else None,
            "until": day(paper.ends) if paper else None, "soon": bool(paper and (paper.ends - today).days <= SOON),
            "problem": broken.problem if broken else None,
            "stands": complaints.progress(broken, firms.get(broken.vendor)) if broken else None})
    closed = [x for x in reports if x.status == "closed"]
    lately = [x for x in closed if x.closed_at > datetime.now(timezone.utc) - timedelta(days=1)]      # older ones are history, not this story
    who = {p.id: p.name for p in await people.everyone(c)}
    going = [*(x for x in reports if x.status not in ("closed", "cancelled")), *lately[:1]]      # and the last one done
    repairs = [{"name": names.get(x.asset, ""), "problem": x.problem, "by": who.get(x.raised_by, ""), "vendor": firms.get(x.vendor),
                "status": x.status, "visit": complaints.progress(x, firms.get(x.vendor)) if x.status == "visit" else None} for x in going[:4]]
    return {"things": things, "repairs": repairs, "broken": len(open_now), "ending": sum(t["soon"] for t in things),
            "spent": f"{sum(x.amount or 0 for x in closed):.0f}",
            "closed": [{"name": names.get(x.asset, ""), "problem": x.problem, "vendor": firms.get(x.vendor),
                        "paid": None if x.amount is None else f"{x.amount:.0f}"} for x in closed[:5]]}
