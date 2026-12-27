"""Dates of a regular service. Code counts them."""
from calendar import monthrange
from datetime import date

SOON = 14                        # days before it is due, we say so


def after(day: date, months: int) -> date:
    """The same day so many months on; the last day of the month where there is no such day."""
    year, month = divmod(day.year * 12 + day.month - 1 + months, 12)
    return date(year, month + 1, min(day.day, monthrange(year, month + 1)[1]))


def stands(due: date, today: date) -> str:
    days = (due - today).days
    return "Overdue" if days < 0 else "Due soon" if days <= SOON else "On time"


def stage(due: date, today: date) -> str | None:
    """What there is to tell the admin about it. None: it is not near yet."""
    return {"Overdue": "overdue", "Due soon": "soon"}.get(stands(due, today))
