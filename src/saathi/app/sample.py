"""Loads a made-up place from sample/*.yaml. Its dates count from today, so the story is true on any day."""
import json
from datetime import date, timedelta
from pathlib import Path

import psycopg
import yaml


def load(owner_url: str, path: Path, prefix: str = "console", visitor: str | None = None, today: date | None = None) -> int:
    """Everybody's address is "<prefix>:<key>", so a sample person can never be a real phone. Returns the tenant."""
    place = yaml.safe_load(path.read_text())
    with psycopg.connect(owner_url) as c:
        new = lambda sql, *a: c.execute(sql + " returning id", a).fetchone()[0]  # noqa: E731
        t = new("insert into tenant (name, visitor) values (%s,%s)", place["place"], visitor)
        day = today or c.execute("select (now() at time zone timezone)::date from tenant where id = %s", (t,)).fetchone()[0]
        after = lambda n: None if n is None else day + timedelta(days=n)  # noqa: E731
        for p in place["people"]:
            new("insert into person (tenant, name, role, address, language) values (%s,%s,%s,%s,%s)",
                t, p["name"], p["role"], f"{prefix}:{p['key']}", p.get("language", "en"))
        vendors = {v["key"]: new(
            "insert into vendor (tenant, name, address, language, messages_ok_at, calls_ok_at) values (%s,%s,%s,%s,"
            " case when %s then now() end, case when %s then now() end)", t, v["name"], f"{prefix}:{v['key']}",
            v.get("language", "en"), v.get("messages_ok", False), v.get("calls_ok", False)) for v in place["vendors"]}
        assets = {a["tag"]: new("insert into asset (tenant, tag, name, place, also_called) values (%s,%s,%s,%s,%s)",
                                t, a["tag"], a["name"], a.get("place"), a.get("also_called", [])) for a in place["assets"]}
        for k in place["contracts"]:
            new("insert into contract (tenant, asset, vendor, kind, starts, ends, parts, covers_rest, exclusions)"
                " values (%s,%s,%s,%s,%s,%s,%s,%s,%s)", t, assets[k["asset"]], vendors[k["vendor"]], k["kind"],
                after(k.get("starts")), after(k["ends"]), json.dumps(k.get("parts", {})), k.get("covers_rest"), k.get("exclusions"))
    return t
