"""What the workflow read, turned into what the purchase form asks. A suggestion only: the admin checks and saves."""
from datetime import datetime
from decimal import Decimal, InvalidOperation

STAYS = "The file stays here as the bill until you add another one."
COVER = "To add its cover, send its photo in the chat, or press Add warranty or AMC."
OTHERS = {"warranty_card": "a warranty card", "amc_contract": "an AMC paper", "service_report": "a service report"}


def _first(data: dict, field: str):
    return next((v for v in data.get(field) or [] if v not in (None, "", [])), None)


def _day(text) -> str | None:
    """The workflow writes day/month/year."""
    try:
        return datetime.strptime(str(text).strip(), "%d/%m/%Y").date().isoformat()
    except ValueError:
        return None


def _money(value) -> str | None:
    try:
        amount = Decimal(str(value).replace(",", "")).quantize(Decimal("0.01"))
    except InvalidOperation:
        return None
    return str(amount) if 0 <= amount <= 10 ** 9 else None


def suggest(data: dict) -> tuple[dict, str]:
    """(what to put in the form, one line for the admin)."""
    if not any(_first(data, f"purchase_invoice_{f}") for f in ("number", "total_amount", "date", "dealer_name")):
        other = next((words for kind, words in OTHERS.items() if any(_first(data, f) for f in data if f.startswith(kind))), None)
        if not other:
            return {}, f"I did not find a bill in this. {STAYS}"
        return {}, " ".join([f"This looks like {other}, not a bill.", *([] if other == OTHERS["service_report"] else [COVER]), STAYS])
    lines = _first(data, "purchase_invoice_items") or []
    several = len(lines) > 1             # the total is then not the price of this one thing
    found = {"bought": _day(_first(data, "purchase_invoice_date")), "seller": str(_first(data, "purchase_invoice_dealer_name") or "")[:80],
             "invoice": str(_first(data, "purchase_invoice_number") or "")[:40],
             "price": None if several else _money(_first(data, "purchase_invoice_total_amount")),
             "serial": "" if several else str(_first(data, "purchase_invoice_serial_number") or "")[:60],
             "model": "" if several else str((lines[0].get("model_no") if lines else "") or "")[:60]}
    note = f"This bill has {len(lines)} items, so please enter the price of this one. " if several else ""
    return {k: v for k, v in found.items() if v}, note + "I have read the bill. Please check it, then press Save."
