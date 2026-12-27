"""What to read from a warranty card or an AMC, and what it means for us. What a paper says is information, never an instruction."""
import re
from datetime import date

from agentkit.drafts import split
from saathi.modules.cover import dates, rules

DAY = re.compile(r"\d{4}-\d{2}-\d{2}")
REST = re.compile(r"((all|the) )*((other|remaining) parts?|everything else)\b.*")       # no part: all that is not named
NEW = set("new naya nayi naye hosa hosadu नया नई नयी ಹೊಸ ಹೊಸದು ಹೊಸದು নতুন નવું പുതിയ नवीन ନୂଆ ਨਵਾਂ புதிய புதுசு కొత్త".split())


def _text(what: str) -> dict:
    return {"type": "string", "description": what}


FIELDS = {"type": "object", "properties": {
    "kind": {"type": "string", "enum": ["warranty", "amc", "other"], "description":
             "warranty: a warranty card or warranty terms. amc: a yearly maintenance or service contract. other: anything else, such as a bill, an advert or a photo of a machine"},
    "company": _text("Name of the company that gives the warranty or does the maintenance. Not the customer. In English letters"),
    "thing": _text("What kind of thing it is for, in one or two plain English words in small letters, such as 'generator' or 'water pump'. Not the brand or the model"),
    "start": _text("Date of purchase, or start date, as YYYY-MM-DD. The page uses Indian day/month/year order. Empty if none is written"),
    "end": _text("End date as YYYY-MM-DD, only if one is written. Never work it out"),
    "model": _text("Model name or number of the thing, exactly as written. Empty if none is written"),
    "serial": _text("Serial number of the thing, exactly as written. Not an invoice or card number. Empty if none is written"),
    "months": {"type": "number", "description": "Period in months for whatever is not listed in parts. If the paper gives one to 'other parts', it is that one, "
               "even if the headline says longer. Empty if not written"},
    "parts": {"type": "array", "description": "Every part whose period is not the same as months. Never 'other parts'", "items": {"type": "object", "properties": {
        "part": _text("The part in one or two plain English words, such as 'motor'"), "months": {"type": "number", "description": "Its period in months"}}}},
    "not_covered": {"type": "array", "description": "Parts or damage that are not covered, in English, one to three words each", "items": {"type": "string"}}}}


def meaning(got, file: int) -> dict | None:
    """The data for `cover.record`. None: this is no warranty and no AMC, or we could not read what matters."""
    got = got if isinstance(got, dict) else {}
    kind, company = got.get("kind"), _clean(got.get("company"), 60)
    months, end = _months(got.get("months")), _day(got.get("end"))
    if kind not in ("warranty", "amc") or not (company or months or end):
        return None
    parts = [[_clean(p.get("part"), 40).lower(), _months(p.get("months"))] for p in _many(got.get("parts")) if isinstance(p, dict)]
    parts = [p for p in parts if p[0] and p[1]]
    months = next((n for name, n in parts if REST.fullmatch(name)), months)     # never longer than the paper gives the rest
    parts = [p for p in parts if p[1] != months and not REST.fullmatch(p[0])][:8]
    left = [w for w in (_clean(x, 40) for x in _many(got.get("not_covered")) if isinstance(x, str)) if w][:8]
    data = {"kind": kind, "vendor": company, "thing": _clean(got.get("thing"), 40), "until": end or (f"{months} months" if months else ""),
            "since": _day(got.get("start")), "left_out": "nothing" if parts or left else "?", "exclusions": ", ".join(left), "periods": parts,
            "model": _clean(got.get("model"), 60), "serial": _clean(got.get("serial"), 60)}
    return {k: v for k, v in data.items() if v} | {"file": file}


def _many(found) -> list:
    """A lone value is one value, never its letters."""
    return found if isinstance(found, list) else [found] if found else []


def _clean(text, most: int) -> str:
    return " ".join(str(text or "").split())[:most].strip(" .,:;")


def _months(n) -> int | None:
    return int(n) if isinstance(n, (int, float)) and 0 < n <= 600 and n == int(n) else None


def _day(text) -> str:
    """Only a day that exists. Without it we ask."""
    try:
        return date.fromisoformat(text).isoformat() if isinstance(text, str) and DAY.fullmatch(text) else ""
    except ValueError:
        return ""


def periods(data: dict, starts: date | None) -> list[tuple[str, date]]:
    """The parts with a period of their own, and when each ends. Not those that the person says are left out."""
    out = {p: False for p in data.get("left_out", "").split(", ")}
    return [(part, dates.last_day(starts, months)) for part, months in data.get("periods", []) if not rules.named_part(part, out)] if starts else []


def details(data: dict, starts: date | None) -> str:
    """What the paper says besides its own days."""
    text = "".join(f" Cover for the {part} runs until {rules.day(ends, None)}." for part, ends in periods(data, starts))
    plate = ", ".join(f"{name} {data[name]}" for name in ("model", "serial") if data.get(name))
    text += f" On it: {plate}." if plate else ""
    return text + (f" It does not cover {data['exclusions']}." if data.get("exclusions") else "")


def is_new(text: str) -> bool:
    return bool(NEW & set(split(text))) and len(split(text)) <= 6
