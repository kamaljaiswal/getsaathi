"""From "Mangalwar" or "day after tomorrow" to a date. Code does this, never a model. In doubt: None, and we ask."""
import re
from datetime import date, time, timedelta

from agentkit.drafts import split
from saathi.modules.complaints.clockwords import digits
from saathi.modules.complaints.daywords import simple

FAR = 60                         # days ahead that we accept
AHEAD = {0: "today aaj ivattu indu आज ಇವತ್ತು ಇಂದು", 1: "tomorrow tmrw tomorow kal kalke agamikal udya udyaa naalai nalai naalaikku nalaikku repu bholi naale nale naaley कल ನಾಳೆ",
         2: "parso parson parsoon porshu parshu poroshu ellundi mattannal nadiddu naadiddu परसों ನಾಡಿದ್ದು"}
WEEK = ("monday mon somvar somwar somavara somvaar somavaara सोमवार ಸೋಮವಾರ", "tuesday tue tues mangalvar mangalwar mangalavara mangalvaar mangalavaara मंगलवार ಮಂಗಳವಾರ",
        "wednesday wed budhvar budhwar budhavara budhvaar budhavaara बुधवार ಬುಧವಾರ",
        "thursday thu thurs guruvar guruwar guruvara guruvaar guruvaara brihaspativar veervar गुरुवार ಗುರುವಾರ",
        "friday fri shukravar shukrawar shukravara shukravaar shukravaara शुक्रवार ಶುಕ್ರವಾರ", "saturday sat shanivar shaniwar shanivara shanivaar shanivaara शनिवार ಶನಿವಾರ",
        "sunday sun ravivar ravivaar raviwar itwar itvar bhanuvara bhanuvaara रविवार इतवार ಭಾನುವಾರ")
MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
NATIVE_MONTHS = {"जनवरी": 1, "फरवरी": 2, "दिसंबर": 12, "ಜನವರಿ": 1, "ಫೆಬ್ರವರಿ": 2, "ಡಿಸೆಂಬರ್": 12}
AFTER = re.compile(r"\b(?:in|after)\s+(\d{1,2}|one|two|three|four|five)\s+days?\b|(?<!\d )\b(\d{1,2}|ek|do|teen|chaar)\s+din\s+(?:ke\s+)?(?:baad|bad|mein|me)\b"
                   r"|(?<!\d )\b(\d{1,2}|ondu|eradu|mooru|naalku)\s+dina\b")
SMALL = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "ek": 1, "do": 2, "teen": 3, "chaar": 4, "ondu": 1, "eradu": 2, "mooru": 3, "naalku": 4}
DATED = re.compile(r"(\d{1,2})(?:st|nd|rd|th)$")
SLASHED = re.compile(r"(?<!\d)(?:(\d{1,2})/(\d{1,2})|(\d{1,2})[/.-](\d{1,2})[/.-](\d{4}|\d{2}))(?![\d/])(?!\s*(?:days?|din|dina|hours?|hrs?|ghante|gante|am|pm|baje)\b)")   # "4.30" is a time
NEGATED = set("""not cant cannot wont dont nahi nahin mat illa beda aagalla agalla नहीं ಇಲ್ಲ ಆಗಲ್ಲ ಬೇಡ
nai nahee नही isnt arent unable except baralla barolla barakagalla aagolla agolla ಬರಲ್ಲ ಬರೋಲ್ಲ
came was were visited yesterday tha thi aaya aaye gaya gaye bandidde bandidvi था थे आया आए गया ಬಂದಿದ್ದೆ""".split())      # "kal" and "Monday" may be past
NOT_DATES = set("floor time machine one unit visit".split())      # "on the 3rd floor"


def find(text: str, today: date) -> date | None:
    """The one day they name, today or later. None: no day, two days, or "not tomorrow"."""
    text = simple(text)
    words = split(text)
    if NEGATED & set(words):
        return None
    plain, found = " ".join(words), set()
    if "day after tomorrow" in plain:
        found.add(today + timedelta(days=2))
        words = split(plain.replace("day after tomorrow", " "))
    for m in AFTER.finditer(plain):
        n = next(g for g in m.groups() if g)
        found.add(today + timedelta(days=SMALL.get(n) or int(n)))
    for m in SLASHED.finditer(text):
        found.add(_on(int(m[1] or m[3]), int(m[2] or m[4]), today, int(m[5]) if m[5] else None))
    named = _month_days(words, today)
    found |= named or {today + timedelta(days=n) for n, names in AHEAD.items() if set(names.split()) & set(words)}
    weekdays = {i for i, names in enumerate(WEEK) if set(names.split()) & set(words)}
    if found and weekdays:                               # "Tuesday the 29th": both must agree
        found = found if {d.weekday() for d in found if d} == weekdays else {None}
    found = found or {today + timedelta(days=(i - today.weekday() - 1) % 7 + 1) for i in weekdays}
    return found.pop() if len(found) == 1 else None


def _month_days(words: list[str], today: date) -> set[date | None]:
    """"29 December", "Dec 29th", "29th", "29 tareekh"."""
    out = set()
    for i, w in enumerate(words):
        near = [words[j] for j in (i - 1, i + 1, i + 2) if 0 <= j < len(words) and (j != i + 2 or words[i + 1] == "of")]
        month = next((n for n in map(_month, near) if n), None)
        dated = DATED.match(w) if words[i + 1:i + 2] == [] or words[i + 1] not in NOT_DATES else None
        if dated or (w.isascii() and w.isdigit() and len(w) < 3 and (month or {"tareekh", "tarikh", "tareek", "तारीख", "ತಾರೀಖು"} & set(near))):
            out.add(_on(int(dated[1] if dated else w), month, today))
    return out


def _month(word: str) -> int | None:
    if word in NATIVE_MONTHS:
        return NATIVE_MONTHS[word]
    full = word[:3] in MONTHS and (len(word) == 3 or date(2000, MONTHS.index(word[:3]) + 1, 1).strftime("%B").lower().startswith(word))
    return MONTHS.index(word[:3]) + 1 if full else None


def _on(day: int, month: int | None, today: date, year: int | None = None) -> date | None:
    """The next such date. None if there is none, such as 31 February."""
    if year:
        year += 2000 if year < 100 else 0
    for n in range(0, 366 if month else 62):
        d = today + timedelta(days=n)
        if d.day == day and month in (None, d.month) and year in (None, d.year):
            return d
    return None


CLOCK = re.compile(r"(?<![\d/.:-])(\d{1,2})(?:[:.](\d{2}))?\s*(a\.?m\b|p\.?m\b|o.?clock|baje|bje|gante|gantege|बजे|ಗಂಟೆ)?", re.IGNORECASE)
NEXT = r"(?=\s*(?:$|[.,!?]|on\b|tomorrow|today|sharp|only|for\b|mon|tue|wed|thu|fri|sat|sun))"
AT = re.compile(r"\b(?:at|by|around)\s+(\d{1,2})" + NEXT, re.IGNORECASE)      # "tomorrow at 11": the hour, with no word after it
MORNING = set("morning subah subha savere belagge beligge सुबह ಬೆಳಗ್ಗೆ ಬೆಳಿಗ್ಗೆ".split())
LATE = set("afternoon evening night raat रात ರಾತ್ರಿ raatri shaam sham dopahar madhyahna madhyaahna sanje saayankaala sayankala शाम दोपहर ಮಧ್ಯಾಹ್ನ ಸಂಜೆ".split())


def find_time(text: str) -> time | None:
    """The one hour they name: "11 baje", "4.30 pm". Without am or pm it is a working hour, 8 to 7. In doubt None. They see it before their yes."""
    text = digits(simple(text))
    found, words = set(), set(split(text))
    text = AT.sub(r" \1 baje ", text)
    for hour, minute, mark in CLOCK.findall(text):
        h, m, mark = int(hour), int(minute or 0), mark.lower().replace(".", "")
        if not mark and not (minute and ":" in text) or h > 23 or m > 59:
            continue
        if mark in ("am", "pm") and h > 12:
            return None
        late = mark == "pm" or mark != "am" and (bool(words & LATE) or not words & MORNING and h < 8)
        found.add(time(h % 12 + 12 if late and h <= 12 else 0 if mark == "am" and h == 12 else h, m))
    return found.pop() if len(found) == 1 else None


def clash(text: str, said: str) -> bool:
    """Does a translation name another weekday, or morning for evening? The numbers alone would not show it."""
    was, now = set(split(text)), set(split(said)) | set(split(simple(said)))
    days = [{i for i, names in enumerate(WEEK) if {n for n in names.split() if len(n) > 3} & w} for w in (was, now)]      # "sun" is also "listen"
    halves = {mark.lower() for *_, mark in CLOCK.findall(text)} & {"am", "pm"}
    return bool(days[0] and days[1] - days[0]) or halves == {"pm"} and bool(MORNING & now) or halves == {"am"} and bool(LATE & now)


def hour(at: time) -> str:
    return f"{at.hour % 12 or 12}{f':{at:%M}' if at.minute else ''} {'am' if at.hour < 12 else 'pm'}"


def say(d: date, at: time | None = None) -> str:
    return f"{d:%A}, {d.day} {d:%B}{f' at {hour(at)}' if at else ''}"
