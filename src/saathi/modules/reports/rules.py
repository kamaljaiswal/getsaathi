"""Does the finished report say what we counted? Read from the file itself, for the words in it come from a model."""
import io
import re

from pypdf import PdfReader

FILE, PAGES = "weekly-report.pdf", 3
WORDS = "two three four five six seven eight nine ten eleven twelve".split()     # a count in letters could not be compared
FIXED = {"8", "60"}              # in the headings of the template


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+", re.sub(r"(?<=\d),(?=\d)", "", text)))


def _texts(what) -> list[str]:
    if isinstance(what, dict):
        return [t for v in what.values() for t in _texts(v)]
    return [t for v in what for t in _texts(v)] if isinstance(what, list) else [str(what)]


def wrong(raw: bytes, figures: dict, look: dict) -> list[str]:
    """What is wrong with it, for our log. Empty: it may be shown."""
    try:
        pdf = PdfReader(io.BytesIO(raw))
        pages = len(pdf.pages)
        text = " ".join(re.sub(rf"\b\d+ / {pages}\b", "", " ".join(p.extract_text().split())) for p in pdf.pages)     # without "1 / 2"
    except Exception as e:
        return [f"not a PDF we can read: {type(e).__name__}"]
    ours = " ".join(_texts(figures) + [look["name"], look["line"]])
    out = [f"{pages} pages"] if pages > PAGES else []
    if strange := _numbers(text) - _numbers(ours) - FIXED:
        out.append(f"numbers that are not ours: {len(strange)}")
    if spelled := {w for w in re.findall(r"[a-z]+", text.lower()) if w in WORDS} - set(re.findall(r"[a-z]+", ours.lower())):
        out.append(f"counts in letters: {', '.join(sorted(spelled))}")
    if re.search(r"\bsafe\b", text.lower()) and not re.search(r"\bsafe\b", ours.lower()):
        out.append("it speaks of safe")
    flat = re.sub(r"\s", "", text).lower()
    rows = [r["asset"] for part in ("still_open", "fixed_this_week", "cover_ending_soon") for r in figures[part]]
    if missing := [x for x in rows if re.sub(r"\s", "", x).lower() not in flat]:
        out.append(f"assets left out: {len(missing)}")
    if missing := {str(v) for v in figures["this_week"].values()} - _numbers(text):
        out.append(f"totals left out: {len(missing)}")
    return out
