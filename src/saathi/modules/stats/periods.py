"""Which days "this month" or "the last 30 days" are. Worked out here, never by the model."""
import re
from datetime import date, timedelta

MONTHS = "january february march april may june july august september october november december".split()
ALL = {"", "all", "ever", "all time", "so far", "in all", "in total", "total", "till now", "until now"}
MOST = 3650                      # days


def _month(year: int, month: int) -> date:
    """The first of it. Month 0 is December of the year before."""
    return date(year + (month - 1) // 12, (month - 1) % 12 + 1, 1)


def period(text: str, today: date) -> tuple[date, date, str] | None:
    """The first and the last day, and how to say it. None if it is not understood: then we say so, and never guess."""
    said = " ".join(re.sub(r"[^\w\s]", " ", text.lower()).split()).removeprefix("in ").removeprefix("the ").removeprefix("during ")
    y, m = today.year, today.month
    if said in ALL:
        return date.min, today, "in all"
    monday, quarter = today - timedelta(days=today.weekday()), _month(y, (m - 1) // 3 * 3 + 1)
    april = date(y if m > 3 else y - 1, 4, 1)
    fixed = {"today": (today, today), "yesterday": (today - timedelta(days=1),) * 2, "this week": (monday, today), "last week": (monday - timedelta(days=7), monday - timedelta(days=1)),
             "this month": (_month(y, m), today), "last month": (_month(y, m - 1), _month(y, m) - timedelta(days=1)), "this quarter": (quarter, today),
             "this year": (date(y, 1, 1), today), "last year": (date(y - 1, 1, 1), date(y - 1, 12, 31)),
             "this financial year": (april, today), "last financial year": (date(april.year - 1, 4, 1), april - timedelta(days=1))}
    if said in fixed:
        start = fixed[said][0]
        named = {"this year": f" ({y})", "last year": f" ({y - 1})", "this month": f" ({MONTHS[start.month - 1].capitalize()} {start.year})",
                 "last month": f" ({MONTHS[start.month - 1].capitalize()} {start.year})"}
        return *fixed[said], said + named.get(said, "")              # else the model may put a year of its own
    if got := re.fullmatch(r"(?:last|past) (\d{1,4}) (day|week|month|year)s?", said):
        n, unit = int(got[1]), got[2]
        if n and n * {"day": 1, "week": 7, "month": 31, "year": 366}[unit] <= MOST:
            back = {"day": n - 1, "week": 7 * n - 1}.get(unit)
            start = today - timedelta(days=back) if back is not None else _month(y, m - (n if unit == "month" else 12 * n)) + timedelta(days=min(today.day, 28) - 1)
            return start, today, f"in the last {n} {unit}{'' if n == 1 else 's'}"
    if got := re.fullmatch(r"([a-z]{3,9})(?: (\d{4}))?", said):
        n = next((i for i, name in enumerate(MONTHS, 1) if name == got[1] or name[:3] == got[1]), None)
        if n:
            year = int(got[2] or (y if n <= m else y - 1))
            return _month(year, n), _month(year, n + 1) - timedelta(days=1), f"in {MONTHS[n - 1].capitalize()} {year}"
    if re.fullmatch(r"20\d\d", said):
        return date(int(said), 1, 1), date(int(said), 12, 31), f"in {said}"
    return None
