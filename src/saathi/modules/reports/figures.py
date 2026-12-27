"""Everything the report says in numbers, counted here. The agent gets this and nothing else: no names of people, no numbers of phones."""
from datetime import date, timedelta
from zoneinfo import ZoneInfo

from agentkit.identity import Caller
from agentkit.storage import db
from saathi.modules import assets, complaints, cover, stats, vendors

WEEKS, AHEAD, MOST = 8, 60, 10
KIND = {"amc": "AMC", "warranty": "Warranty"}


def say(d: date | None) -> str:
    return f"{d.day} {d:%b} {d.year}" if d else ""


def _stands(x, today: date) -> str:
    if x.status == "visit" and x.visit_day:
        return f"Visit {'booked for' if x.visit_day >= today else 'was due on'} {say(x.visit_day)}"
    return {"told": "No answer from the vendor yet", "refused": "The vendor said no", "fixed": "Said to be fixed, not closed yet"}.get(x.status, "No vendor told yet")


async def figures(c, me: Caller, last: date) -> dict:
    """The seven days up to `last`. Amounts in whole rupees. What is open is what is open now."""
    first, found = last - timedelta(days=6), await stats.everything_repaired(c, me)
    paid = lambda some: round(sum(x.amount or 0 for x in some))  # noqa: E731
    reported = lambda a, b: [x for x in found if a <= x.reported <= b]  # noqa: E731
    fixed = lambda a, b: [x for x in found if x.closed and a <= x.closed <= b]  # noqa: E731
    before = (first - timedelta(days=7), first - timedelta(days=1))
    things = {a.id: a for a in await assets.everything(c, retired=True)}
    firms = {v.id: v.name for v in await vendors.everyone(c)}
    here = await stats.everything(c, me)
    still = [x for x in reversed(await complaints.recent(c, me, 1000)) if x.status not in ("closed", "cancelled")]
    done = sorted(fixed(first, last), key=lambda x: x.closed)
    weeks = [(first - timedelta(days=7 * i), last - timedelta(days=7 * i)) for i in reversed(range(WEEKS))]
    name = lambda id: {"asset": things[id].name, "tag": things[id].tag}  # noqa: E731
    ending = await cover.ending(c, AHEAD)
    calls, noted = await db.logged(c, "call", first, last), await db.logged(c, "complaints.report", first, last)
    visitor = (await db.one(c, "select visitor is not null as v from tenant where id = %s", me.tenant))["v"]
    day, zone = await db.today(c), ZoneInfo((await db.one(c, "select timezone from tenant where id = %s", me.tenant))["timezone"])
    return {
        "week": f"{say(first)} to {say(last)}",
        "made_up_data": visitor,
        "this_week": {"reported": len(reported(first, last)), "fixed": len(done), "still_open": len(still), "spent": paid(done)},
        "week_before": {"reported": len(reported(*before)), "fixed": len(fixed(*before)), "spent": paid(fixed(*before))},
        "voice_calls": {"calls": len(calls), "minutes": round(sum(x["seconds"] for x in calls) / 60), "repairs_reported_by_voice": sum(x.get("by") == "voice" and "complaint" in x for x in noted),
                        "calls_week_before": len(await db.logged(c, "call", *before))},
        "still_open": [name(x.asset) | {"problem": x.problem, "vendor": firms.get(x.vendor, "Nobody yet"), "days_open": (day - x.created_at.astimezone(zone).date()).days, "status": _stands(x, day)}
                       for x in still[:MOST]],
        "still_open_not_listed": max(0, len(still) - MOST),
        "fixed_this_week": [name(x.asset) | {"problem": x.problem, "vendor": x.vendor or "No vendor", "fixed_on": say(x.closed), "cost": None if x.amount is None else round(x.amount)} for x in done[:MOST]],
        "fixed_not_listed": max(0, len(done) - MOST),
        "cover_ending_soon": [name(k.asset) | {"cover": KIND[k.kind], "vendor": firms[k.vendor], "ends": say(k.ends), "days_left": (k.ends - day).days} for k in ending[:5]],
        "cover_ending_not_listed": max(0, len(ending) - 5),
        "assets": len(here), "assets_without_cover": sum(not a.covered for a in here),
        "most_repaired_in_8_weeks": [name(id) | {"times": n, "spent": round(cost)} for id, _, n, cost in stats.most_repaired(reported(weeks[0][0], last))],
        "last_8_weeks": [{"from": f"{a.day} {a:%b}", "reported": len(reported(a, b)), "spent": paid(fixed(a, b))} for a, b in weeks],
    }
