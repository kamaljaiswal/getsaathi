"""Loads a made-up place from sample/*.yaml. Its dates count from today, so the story is true on any day."""
import csv
import json
from datetime import date, timedelta
from pathlib import Path

import psycopg
import yaml

from saathi.app import manner
from saathi.modules.guidance import pairs


def read(path: Path) -> dict:
    """The place as written. Its things and its answers may each be in a CSV beside it, one row each."""
    place = yaml.safe_load(path.read_text())
    if isinstance(place.get("answers"), str):
        place["answers"] = [{"question": q, "answer": a} for q, a in pairs(place["answers"], (path.parent / place["answers"]).read_bytes())]
    if isinstance(place.get("assets"), str):
        with open(path.parent / place["assets"], newline="", encoding="utf-8") as f:
            rows = [{k: v.strip() for k, v in r.items() if v and v.strip()} for r in csv.DictReader(f)]
        place["assets"] = [_thing(r) for r in rows]
        place["contracts"] = place.get("contracts", []) + [_cover(r) for r in rows if "cover_vendor" in r]
    return place


def _list(typed: str) -> list[str]:
    return [x.strip() for x in typed.split(";") if x.strip()]


def _thing(r: dict) -> dict:
    words = {k: r[k] for k in ("tag", "name", "place", "seller", "invoice", "model", "serial", "photo", "category", "keeper") if k in r}
    return words | {"also_called": _list(r.get("also_called", "")), "bought": int(r["bought_days"]) if "bought_days" in r else None,
                    "price": float(r["price"]) if "price" in r else None}


def _cover(r: dict) -> dict:
    parts = {p: True for p in _list(r.get("parts_covered", ""))} | {p: False for p in _list(r.get("parts_not_covered", ""))}
    return {"asset": r["tag"], "vendor": r["cover_vendor"], "kind": r["cover_kind"], "ends": int(r["cover_ends_days"]), "parts": parts,
            "starts": int(r["cover_starts_days"]) if "cover_starts_days" in r else None, "cost": float(r["cover_cost"]) if "cover_cost" in r else None,
            "covers_rest": {"yes": True, "no": False}.get(r.get("covers_rest", ""))}


def load(owner_url: str, path: Path, prefix: str = "console", visitor: str | None = None, today: date | None = None,
         hours: int | None = None, real: dict[str, str] | None = None, history: bool = False) -> int:
    """Everybody's address is "<prefix>:<key>", so a sample person can never be a real phone. Returns the tenant.

    hours: how long it is kept. real: addresses of real people instead; whoever is not in it gets no messages.
    history: also its made-up repairs of the past, for the simulation.
    """
    place = read(path)
    address = lambda key: real.get(key) if real is not None else f"{prefix}:{key}"  # noqa: E731
    with psycopg.connect(owner_url) as c:
        new = lambda sql, *a: c.execute(sql + " returning id", a).fetchone()[0]  # noqa: E731
        t = new("insert into tenant (name, visitor, expires_at, brand, manner) values (%s, %s, now() + make_interval(hours => %s), %s, %s)",
                place["place"], visitor, hours, json.dumps(place["brand"]) if "brand" in place else None, manner.read(place.get("manner")))
        day = today or c.execute("select (now() at time zone timezone)::date from tenant where id = %s", (t,)).fetchone()[0]
        after = lambda n: None if n is None else day + timedelta(days=n)  # noqa: E731
        first = next((p["key"] for p in place["people"] if p["role"] == "manager"), None)
        staff = {}
        for p in place["people"]:
            staff[p["key"]] = new("insert into person (tenant, name, role, owner, address, language) values (%s,%s,%s,%s,%s,%s)",
                t, p["name"], p["role"], p["key"] == first, address(p["key"]), p.get("language", "en"))
        vendors = {v["key"]: new(
            "insert into vendor (tenant, name, address, language, messages_ok_at, calls_ok_at) values (%s,%s,%s,%s,"
            " case when %s then now() end, case when %s then now() end)", t, v["name"], address(v["key"]),
            v.get("language", "en"), v.get("messages_ok", False) and bool(address(v["key"])), v.get("calls_ok", False)) for v in place["vendors"]}
        assets = {a["tag"]: new("insert into asset (tenant, tag, name, place, also_called, bought, price, seller, invoice, model, serial, photo, category, keeper) values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                                t, a["tag"], a["name"], a.get("place"), a.get("also_called", []), after(a.get("bought")), a.get("price"), a.get("seller"),
                                a.get("invoice"), a.get("model"), a.get("serial"), a.get("photo"), a.get("category"), staff.get(a.get("keeper"))) for a in place["assets"]}
        for k in place["contracts"]:
            new("insert into contract (tenant, asset, vendor, kind, starts, ends, parts, covers_rest, exclusions, cost)"
                " values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)", t, assets[k["asset"]], vendors[k["vendor"]], k["kind"],
                after(k.get("starts")), after(k["ends"]), json.dumps(k.get("parts", {})), k.get("covers_rest"), k.get("exclusions"), k.get("cost"))
        for r in place.get("history", []) if history else []:
            new("insert into complaint (tenant, asset, problem, raised_by, vendor, status, amount, created_at, told_at, closed_at)"
                " values (%s,%s,%s,%s,%s,'closed',%s, %s::date + time '10:00', %s::date + time '10:05', %s::date + time '16:00')",
                t, assets[r["asset"]], r["problem"], staff[r["by"]], vendors.get(r.get("vendor")), r.get("cost"), after(r["reported"]), after(r["reported"]) if r.get("vendor") else None, after(r["closed"]))
        for s in place.get("services", []):
            c.execute("insert into service_plan (tenant, asset, every, due) values (%s, %s, %s, %s)", (t, assets[s["asset"]], s["every"], after(s["due"])))
        for f in place.get("answers", []):
            c.execute("insert into faq (tenant, question, answer) values (%s, %s, %s)", (t, f["question"], f["answer"]))
    return t
