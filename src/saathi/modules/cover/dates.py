"""From "31 March 2027", "1 year" or "do saal" to the days of a paper. Code does this, never a model. In doubt: None, and we ask."""
import re
from calendar import monthrange
from datetime import date, timedelta

MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
NATIVE = [("जनवरी", "ಜನವರಿ"), ("फरवरी", "ಫೆಬ್ರವರಿ"), ("मार्च", "ಮಾರ್ಚ್"), ("अप्रैल", "ಏಪ್ರಿಲ್"), ("मई", "ಮೇ"), ("जून", "ಜೂನ್"), ("जुलाई", "ಜುಲೈ"),
          ("अगस्त", "ಆಗಸ್ಟ್"), ("सितंबर", "ಸೆಪ್ಟೆಂಬರ್"), ("अक्टूबर", "ಅಕ್ಟೋಬರ್"), ("नवंबर", "ನವೆಂಬರ್"), ("दिसंबर", "ಡಿಸೆಂಬರ್")]
ONES = {w: n for n, names in {1: "one a an another ek ondu एक ಒಂದು", 2: "two do eradu दो ಎರಡು", 3: "three teen mooru तीन ಮೂರು", 4: "four chaar char naalku चार ನಾಲ್ಕು",
                              5: "five paanch panch aidu पांच पाँच ಐದು", 6: "six chhe chah aaru छह ಆರು", 10: "ten das hattu दस ಹತ್ತು"}.items() for w in names.split()}
L = r"[^\W\d_\u0900-\u0cff]|[\u0900-\u0963\u0970-\u097f\u0c80-\u0ce5]"      # a letter; the signs of Hindi and Kannada are letters too
END = r"(?![\w\u0900-\u097f\u0c80-\u0cff])"
YEAR = r"(?:years?|yrs?|saal|sal|varsha|साल|वर्ष|ವರ್ಷ)"
MONTH = r"(?:months?|mahin[ae]|mahine|tingal[ua]?|महीन[ाे]|ತಿಂಗಳು?)"
MORE = r"(?:(?:more|extra|full|aur|और|ಇನ್ನೂ)\s+)?"           # "one more year"
FROM_NOW = re.compile(r"\s*(?:from|since|starting|starts|as\s+of)?\s*(?:from\s+)?(?:today|now|aaj|आज|ivattu|ಇವತ್ತು)(?:\s+(?:se|से|inda|onwards?))?\W*", re.IGNORECASE)
LASTS = re.compile(rf"(?<![\w.])(\d+(?:\.5)?|(?:{L})+)\s*-?\s*{MORE}(?:({YEAR})|({MONTH})){END}")
NUMBERS = re.compile(r"(?<!\d)(?:(\d{4})-(\d{1,2})-(\d{1,2})|(\d{1,2})[/.-](\d{1,2})[/.-](\d{4}|\d{2}))(?!\d)")
WORDS = re.compile(rf"(?:(?<!\d)(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?)?((?:{L}){{2,}})\.?,?(?:\s+(\d{{4}}))?{END}")


def span(until: str, since: str, today: date, after: date | None = None) -> tuple[date | None, date | None]:
    """When it starts, if they said so, and when it ends. "1 year" counts from its start, or from `after`, the end of the one it renews, or from today."""
    ends, begins = named(until, today), [today] if FROM_NOW.fullmatch(since) else named(since, today - timedelta(days=300))
    if len(ends) == 1 and lasts(until):                  # "1 year from 1 April"
        ends, begins = [], ends
    if len(ends) == 2 and ends[0] < ends[1]:             # "from 1 April to 31 March"
        return ends[0], ends[1]
    start = begins[0] if len(begins) == 1 else None
    if len(ends) == 1:
        return start, ends[0]
    months = lasts(until)
    if ends or not months or since and not start:
        return start, None
    start = start or (after + timedelta(days=1) if after else today)
    return start, last_day(start, months)


def last_day(start: date, months: int) -> date:
    return _later(start, months) - timedelta(days=1)


def lasts(text: str) -> int | None:
    """In months."""
    found = []
    for n, year, _ in LASTS.findall(text.lower()):
        n = ONES.get(n) if not n[0].isdigit() else float(n)
        found.append(None if n is None else n * (12 if year else 1))
    return int(found[0]) if len(found) == 1 and found[0] and found[0] == int(found[0]) and found[0] <= 600 else None


def named(text: str, today: date) -> list[date]:
    """The days in these words, in their order. A month alone is its last day; without a year, the next one."""
    text, found = "".join(str(int(ch)) if ch.isdecimal() else ch for ch in text.lower()), []
    for m in NUMBERS.finditer(text):
        y, mo, d = (m[1], m[2], m[3]) if m[1] else (m[6], m[5], m[4])
        found.append((m.start(), _day(int(y) + (2000 if len(y) == 2 else 0), int(mo), int(d))))
    for m in WORDS.finditer(NUMBERS.sub(lambda m: " " * len(m[0]), text)):
        month = _month(m[2])
        if not month:
            continue
        year = int(m[3]) if m[3] else today.year
        day = _day(year, month, int(m[1]) if m[1] else monthrange(year, month)[1])
        if day and not m[3] and day < today:
            day = _day(year + 1, month, int(m[1]) if m[1] else monthrange(year + 1, month)[1])
        found.append((m.start(), day))
    return [d for _, d in sorted(found, key=lambda f: f[0])] if all(d for _, d in found) else []


def _month(word: str) -> int | None:
    for n, names in enumerate(NATIVE, 1):
        if word in names:
            return n
    full = [n for n, short in enumerate(MONTHS, 1) if word[:3] == short]
    return full[0] if full and (len(word) in (3, 4) and word != "marc" or date(2000, full[0], 1).strftime("%B").lower() == word) else None


def _day(year: int, month: int, day: int) -> date | None:
    try:
        return date(year, month, day)
    except ValueError:
        return None


def _later(d: date, months: int) -> date:
    y, m = divmod(d.month - 1 + months, 12)
    return date(d.year + y, m + 1, min(d.day, monthrange(d.year + y, m + 1)[1]))
