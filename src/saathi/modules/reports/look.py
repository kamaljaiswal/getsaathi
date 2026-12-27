"""The brand kit of a place, as its reports wear it: name, logo, colour, and a line at the bottom."""
import base64
import re
from dataclasses import dataclass
from pathlib import Path

from agentkit.storage import db

OURS = "#0f6e63"                 # for a place without a colour of its own


@dataclass(frozen=True)
class Look:
    name: str
    line: str
    colour: str
    logo: str                    # a data address, or empty
    weekly: bool                 # make one by itself every Monday
    own_logo: bool               # added here, not the one of the app


async def look(c, tenant: int, pictures: Path) -> Look:
    """What was set for reports, else what the place wears in the app."""
    place = await db.one(c, "select name, brand from tenant where id = %s", tenant)
    own, brand = await db.one(c, "select name, line, colour, logo, weekly from report_look") or {}, place["brand"] or {}
    logo = f"data:image/png;base64,{base64.b64encode(own['logo']).decode()}" if own.get("logo") else ""
    if not logo and re.fullmatch(r"[a-z0-9-]+\.svg", brand.get("logo", "")) and (pictures / brand["logo"]).is_file():
        logo = f"data:image/svg+xml;base64,{base64.b64encode((pictures / brand['logo']).read_bytes()).decode()}"
    return Look(own.get("name") or place["name"], own.get("line") or "", own.get("colour") or brand.get("colour") or OURS, logo, bool(own.get("weekly")), bool(own.get("logo")))


async def save(c, tenant: int, **what) -> None:
    """Only the fields that are given."""
    known = [k for k in ("name", "line", "colour", "logo", "weekly") if k in what]
    await c.execute(f"insert into report_look (tenant, {', '.join(known)}) values (%s{', %s' * len(known)})"
                    f" on conflict (tenant) do update set {', '.join(f'{k} = excluded.{k}' for k in known)}", (tenant, *(what[k] for k in known)))


async def weekly(c) -> bool:
    return bool(await db.one(c, "select 1 as yes from report_look where weekly"))


def clear_enough(colour: str) -> bool:
    """Can large letters in this colour be read on white paper? A contrast of 3 to 1, as WCAG asks."""
    part = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = (x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in part)
    return 1.05 / (0.2126 * r + 0.7152 * g + 0.0722 * b + 0.05) >= 3
