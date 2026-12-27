"""What the workflow read, turned into what the purchase form asks. A suggestion only: the admin checks and saves.

The workflow gives each field as a list. An answer in another shape must not fill in a wrong value or stop the upload.
"""
from datetime import datetime
from decimal import Decimal, InvalidOperation

STAYS = "The file stays here as the bill until you add another one."
COVER = "To add its cover, send its photo in the chat, or press Add warranty or AMC."
OTHERS = {"warranty_card": "a warranty card", "amc_contract": "an AMC paper", "service_report": "a service report"}
EMPTY = (None, "", [], {})
DAYS = ("%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%Y-%m-%d", "%d %B %Y", "%d %b %Y", "%d-%b-%Y")


def _all(data: dict, field: str) -> list:
    """A lone value is one value, never its letters."""
    found = data.get(field)
    return [v for v in (found if isinstance(found, list) else [found]) if v not in EMPTY]


def _first(data: dict, field: str):
    """The first plain value: words or a number. Anything with parts inside is left out."""
    return next((v for v in _all(data, field) if isinstance(v, (str, int, float)) and not isinstance(v, bool)), None)


def _lines(data: dict) -> list:
    """The bill's items: a list for each bill, or the items themselves."""
    found = _all(data, "purchase_invoice_items")
    return found[0] if found and isinstance(found[0], list) else found


def _day(text) -> str | None:
    """The workflow writes day/month/year, and sometimes as the bill has it. Never month before day."""
    said = " ".join(str(text).replace(",", " ").split())
    for how in DAYS:
        try:
            return datetime.strptime(said, how).date().isoformat()
        except ValueError:
            pass
    return None


def _money(value) -> str | None:
    try:
        amount = Decimal(str(value).replace(",", "")).quantize(Decimal("0.01"))
    except InvalidOperation:
        return None
    return str(amount) if 0 <= amount <= 10 ** 9 else None


def suggest(data) -> tuple[dict, str]:
    """(what to put in the form, one line for the admin)."""
    data = data if isinstance(data, dict) else {}
    if not any(_first(data, f"purchase_invoice_{f}") is not None for f in ("number", "total_amount", "date", "dealer_name")):
        other = next((words for kind, words in OTHERS.items() if any(_all(data, f) for f in data if f.startswith(kind))), None)
        if not other:
            return {}, f"I did not find a bill in this. {STAYS}"
        return {}, " ".join([f"This looks like {other}, not a bill.", *([] if other == OTHERS["service_report"] else [COVER]), STAYS])
    lines = _lines(data)
    several = len(lines) > 1             # the total is then not the price of this one thing
    line = lines[0] if lines and isinstance(lines[0], dict) else {}
    found = {"bought": _day(_first(data, "purchase_invoice_date")), "seller": str(_first(data, "purchase_invoice_dealer_name") or "")[:80],
             "invoice": str(_first(data, "purchase_invoice_number") or "")[:40],
             "price": None if several else _money(_first(data, "purchase_invoice_total_amount")),
             "serial": "" if several else str(_first(data, "purchase_invoice_serial_number") or "")[:60],
             "model": "" if several else str(_first(line, "model_no") or "")[:60]}
    note = f"This bill has {len(lines)} items, so please enter the price of this one. " if several else ""
    return {k: v for k, v in found.items() if v}, note + "I have read the bill. Please check it, then press Save."
