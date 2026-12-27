"""The panel's things: who to call first for each, what its papers cover, when it was last seen and what happened to it. Read only."""
from datetime import date

from agentkit.identity import Caller
from agentkit.storage import db
from saathi.app import repairs
from saathi.modules import assets, checks, complaints, cover, people, stats, upkeep, vendors

SOON = 30                        # days
STATES = {"open": ("Reported", "bad"), "refused": ("Refused", "bad"), "told": ("With vendor", "warn"), "visit": ("Visit booked", "warn"),
          "fixed": ("Ready to close", "good")}


def _day(d: date) -> str:
    return f"{d.day} {d:%b %Y}"


def _state(status: str | None, lost: bool = False) -> dict:
    text, tone = ("Not found", "bad") if lost else STATES[status] if status else ("Working", "grey")
    return {"state": text, "tone": tone}


def _lost(x: checks.Line | None) -> bool:
    return bool(x and x.found == "missing" and not x.settled_at)


def _last(x: checks.Line, names: dict[int, str], where) -> dict:
    """What somebody saw, on which day, for its page."""
    says = {"here": "Here", "moved": f"Moved: {x.note}", "missing": "Found again" if x.settled_at else "Not found", "damaged": f"Damaged: {x.note}"}
    return {"says": says[x.found], "tone": {"here": "good", "missing": "grey" if x.settled_at else "bad"}.get(x.found, "warn"),
            "by": names.get(x.seen_by, "somebody who has left"), "on": _day(x.seen_at.astimezone(where).date())}


def _in_force(k: cover.Contract, today: date) -> bool:
    return k.ends >= today and (k.starts is None or k.starts <= today)


def _call(d: cover.Decision) -> str | None:
    """Whom to call first, or None: no paper names anybody."""
    if d.answer == "choose":
        return " or ".join(v.name for v in d.options)
    return d.vendor.name if d.answer != "none" and d.vendor else None


async def everything(c, me: Caller) -> list[dict]:
    today, broken = await db.today(c), await complaints.broken(c)
    firms = {v.id: v for v in await vendors.everyone(c)}
    papers, spent = await cover.papers(c), await complaints.spent(c, me)
    owned, pictures = await complaints.ownership(c, me), await assets.pictures(c)
    bought, kept, looked = await assets.all_bought(c), await assets.profiles(c), await checks.latest(c)
    names = {p.id: p.name for p in await people.everyone(c)}
    out = []
    for a in await assets.everything(c):
        own = [k for k in papers if k.asset == a.id]
        d = cover.choose([k for k in own if _in_force(k, today)], firms, None, today)
        k, last = d.contract, cover.lapsed(d, own, firms, today).ended
        line = {"id": a.id, "tag": a.tag, "name": a.name, "place": a.place or "", "photo": pictures.get(a.id), "broken": broken.get(a.id, "fixed") != "fixed", "call": _call(d),
                "cover": f"{cover.KINDS[k.kind].capitalize() if k.kind != 'amc' else 'AMC'} to {_day(k.ends)}" if k else None,
                "ended": f"{cover.KINDS[last.kind].capitalize() if last.kind != 'amc' else 'AMC'} ended {_day(last.ends)}" if last else None,
                "ending": bool(k and (k.ends - today).days <= SOON)} | _state(broken.get(a.id), _lost(looked.get(a.id)))
        line |= {"category": kept[a.id].category or "", "keeper": names.get(kept[a.id].keeper, "")}
        line["find"] = " ".join(x for x in (bought[a.id]["model"], bought[a.id]["serial"], me.role == "manager" and bought[a.id]["invoice"]) if x)     # bills: admins only
        out.append(line | ({"spent": float(spent.get(a.id, 0)), "total": float(owned[a.id]["total"])} if me.role == "manager" else {}))
    return out


async def retired(c, me: Caller) -> list[dict]:
    """What has left, the last one first. What a buyer paid is for admins."""
    names = {a.id: a for a in await assets.everything(c, retired=True)}
    return [{"id": id, "tag": names[id].tag, "name": names[id].name, "how": assets.HOW[x.how], "on": _day(x.on)}
            | ({"amount": x.amount and float(x.amount)} if me.role == "manager" else {}) for id, x in (await assets.left(c)).items()]


async def one(c, me: Caller, id: int) -> dict | None:
    a = next((a for a in await assets.everything(c, retired=True) if a.id == id), None)
    if not a:
        return None
    today, firms = await db.today(c), {v.id: v for v in await vendors.everyone(c)}
    papers = await cover.papers(c, id)
    d = cover.choose([k for k in papers if _in_force(k, today)], firms, None, today)
    why = cover.phrase(cover.lapsed(d, papers, firms, today), None)
    if d.answer != "none" and d.vendor and not repairs.reach(d.vendor):
        why += f" {d.vendor.name} gets no messages from me, so please call them."
    done = await repairs.everything(c, me, id)
    out = {"id": a.id, "tag": a.tag, "name": a.name, "place": a.place or "", "photo": (await assets.pictures(c)).get(a.id), "call": _call(d), "why": why,
           "papers": [_paper(k, firms[k.vendor].name, today, _own(k, papers)) for k in papers if not _inside(k, papers)], "open": done["open"], "closed": done["closed"]}
    if me.role == "manager":
        out["spent"] = float((await complaints.spent(c, me)).get(id, 0))
        m, paid = (await complaints.ownership(c, me))[id], await cover.paid(c)
        out["money"] = {"bought": m["bought"] and m["bought"].isoformat(), "price": m["price"] and float(m["price"]), "seller": m["seller"] or "",
                        "invoice": m["invoice"] or "", "model": m["model"] or "", "serial": m["serial"] or "", "bill": m["invoice_file"], "cover": float(m["cover_cost"]), "repairs": float(m["repair_cost"]),
                        "total": float(m["total"]), "papers": [{"id": k.id, "title": f"{firms[k.vendor].name}, {cover.KINDS[k.kind]} to {_day(k.ends)}",
                                                                "cost": paid[k.id]["cost"] and float(paid[k.id]["cost"])} for k in papers if not _inside(k, papers)]}
    kept, names, seen = (await assets.profiles(c))[id], {p.id: p.name for p in await people.everyone(c)}, await checks.of(c, id)
    where, plate = await repairs.zone(c, me), (await assets.all_bought(c))[id]
    out |= {"model": plate["model"] or "", "serial": plate["serial"] or "", "bought": plate["bought"] and _day(plate["bought"]),
            "life": [{"on": _day(e.on), "what": e.what, "tone": e.tone} | ({"amount": None if e.amount is None else float(e.amount)} if me.role == "manager" else {}) for e in await stats.life(c, me, id)]}
    out |= {"category": kept.category or "", "keeper": names.get(kept.keeper, ""), "checks": [_last(x, names, where) for x in seen]}
    if me.role == "manager":
        out |= {"keeper_id": kept.keeper, "people": [{"id": i, "name": n} for i, n in names.items()],
                "categories": sorted({p.category for p in (await assets.profiles(c)).values() if p.category})}
    due = await upkeep.plan(c, id)
    out["service"] = due and {"every": due.every, "due": due.due.isoformat(), "next": _day(due.due), "stands": upkeep.stands(due.due, today), "last": due.last and _day(due.last)}
    gone = next((x for x in await retired(c, me) if x["id"] == id), None)
    out["documents"] = [{"name": f"{p['title']} paper", "file": p["file"]} for p in out["papers"]]
    if me.role == "manager":                             # the bill and what is missing: admins only
        money = out["money"]
        out["documents"].insert(0, {"name": "Purchase bill", "file": money["bill"]})
        out["glance"] = _glance(plate["bought"], today, len(done["open"]) + len(done["closed"]), money)
        out["missing"] = [] if gone else _missing(money, out["documents"])
    return out | {"retired": gone} | ({"state": "Retired", "tone": "grey"} if gone else _state((await complaints.broken(c)).get(id), _lost(seen[0] if seen else None)))


def _age(bought: date, today: date) -> str:
    months = max(0, (today.year - bought.year) * 12 + today.month - bought.month - (today.day < bought.day))
    years, rest = divmod(months, 12)
    said = [f"{n} {word}{'' if n == 1 else 's'}" for n, word in ((years, "year"), (rest, "month")) if n]
    return " ".join(said) or "Under a month"


def _glance(bought: date | None, today: date, reports: int, money: dict) -> list[dict]:
    """The facts that "repair or replace?" starts from. Figures only, no advice."""
    price, repairs = money["price"], money["repairs"]
    share = f"{round(100 * repairs / price)}% of the price" if price and repairs else ""
    return [{"k": "Age", "v": _age(bought, today) if bought else "Purchase date not recorded"}, {"k": "Faults reported", "v": str(reports)},
            {"k": "Paid for repairs", "amount": repairs, "v": share}]


def _missing(money: dict, documents: list[dict]) -> list[str]:
    """What an asset record should have and this one has not."""
    wanted = (("purchase date", money["bought"]), ("price", money["price"] is not None), ("purchase bill", money["bill"]),
              ("warranty or AMC paper", any(d["file"] for d in documents[1:])), ("model", money["model"]), ("serial number", money["serial"]))
    return [name for name, there in wanted if not there]


def _own(k: cover.Contract, papers: list[cover.Contract]) -> dict[str, date]:
    """Parts that the same photo gives a period of their own, and when each ends."""
    return {part: o.ends for o in papers if k.file and o.file == k.file and o.covers_rest is False and k.covers_rest is not False for part in o.parts}


def _inside(k: cover.Contract, papers: list[cover.Contract]) -> bool:
    """Is it only such a part? It is shown with the rest of its paper."""
    return bool(k.file) and k.covers_rest is False and any(o.file == k.file and o.covers_rest is not False for o in papers)


def _paper(k: cover.Contract, vendor: str, today: date, own: dict[str, date]) -> dict:
    """What it says, line by line. What it does not say is said too."""
    stands = "Ended" if k.ends < today else "Not started" if k.starts and k.starts > today else "In force"
    lines = [{"k": part.capitalize(), "v": f"{'Ended' if own[part] < today else 'Covered to'} {_day(own[part])}" if part in own else "Covered" if yes else "Not covered"} for part, yes in k.parts.items()]
    lines.append({"k": "Everything else" if lines else "Repairs", "v": {True: "Covered", False: "Not covered", None: "The paper does not say"}[k.covers_rest]})
    if k.exclusions:
        lines.append({"k": "Left out", "v": k.exclusions})
    return {"title": f"{vendor}, {cover.KINDS[k.kind]}", "stands": stands, "from": _day(k.starts) if k.starts else None, "to": _day(k.ends),
            "file": k.file, "soon": stands == "In force" and (k.ends - today).days <= SOON, "lines": lines}
