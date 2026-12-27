"""May an agent's words go out? What it claims, and every number and date in it, must come from the tools, the records or the talk."""
import re

from agentkit.agent import Fault
from saathi.app import words

LOOKS = ("complaints_mine", "complaints_cost", "stats_")          # they tell of what was done before
SAFE, DONE, NUMBERS = "calls it safe", "claims it is done", "numbers nobody gave"
SAY = {
    SAFE: "Never say or suggest that something is safe to use. Say to stop using it and to ask a technician.",
    DONE: "Nothing was saved, sent or told to anybody. Do not say that it was, or that you will do it. Tell only what you looked up.",
    NUMBERS: "It had numbers or dates that no tool gave. Use only numbers and dates that stand in what the tools returned, exactly as they stand there."
             " Do not add up, count or work out anything. If it is not there, say that you do not know.",
}
MONTHS = {name: i for i, names in enumerate((
    "january jan जनवरी ಜನವರಿ", "february feb फरवरी फ़रवरी ಫೆಬ್ರವರಿ", "march mar मार्च ಮಾರ್ಚ್", "april apr अप्रैल ಏಪ್ರಿಲ್", "may मई ಮೇ", "june jun जून ಜೂನ್",
    "july jul जुलाई ಜುಲೈ", "august aug अगस्त ಆಗಸ್ಟ್", "september sept sep सितंबर सितम्बर ಸೆಪ್ಟೆಂಬರ್", "october oct अक्टूबर अक्तूबर ಅಕ್ಟೋಬರ್",
    "november nov नवंबर नवम्बर ನವೆಂಬರ್", "december dec दिसंबर दिसम्बर ಡಿಸೆಂಬರ್"), 1) for name in names.split()}
_MONTH = "|".join(sorted(MONTHS, key=len, reverse=True))
DAY_FIRST = re.compile(rf"(\d+)(?:st|nd|rd|th)?\s+(?:of\s+)?({_MONTH})(?!\w)", re.IGNORECASE)
MONTH_FIRST = re.compile(rf"(?<!\w)({_MONTH})\s+(\d+)", re.IGNORECASE)
ISO = re.compile(r"\b(\d{4})-(\d\d)-(\d\d)\b")
NUMBERED = re.compile(r"^\s*\d+[.)]\s+", re.MULTILINE)       # "1. " before the lines of a list
PLAIN = re.compile(r"(?<=\d),(?=\d)|(?<=\d)\.0+(?!\d)")      # 12,000 and 450.00


def _numbers(text: str) -> set[str]:
    """In any script: ३ is 3. "11.5" is one number, "11:30" two."""
    return {".".join(str(int(part)) for part in n.split(".")) for n in re.findall(r"\d+(?:\.\d+)?", PLAIN.sub("", text))}


def _dates(text: str) -> set[tuple[int, int]]:
    """Which number stands beside which month: 29 July is not 29 June, though both 29 and July may be on record."""
    return ({(int(n), MONTHS[m.lower()]) for n, m in DAY_FIRST.findall(text)} | {(int(n), MONTHS[m.lower()]) for m, n in MONTH_FIRST.findall(text)}
            | {(int(n), int(m)) for y, m, d in ISO.findall(text) for n in (y, d)})


def strange(text: str, known: str) -> list[str]:
    """The numbers and dates in the text that nobody gave."""
    said, there = NUMBERED.sub("", text), _dates(known)
    years = {(y, m) for m, y in re.findall(rf"({_MONTH})[ ,]+(?:\d{{1,2}},?\s+)?(\d{{4}})", known, re.IGNORECASE)}
    there |= {(int(y), MONTHS[m.lower()]) for y, m in years}
    return sorted(_numbers(said) - _numbers(known)) + [f"{n} month {m}" for n, m in sorted(_dates(said) - there)]


def review(text: str, tools: tuple[str, ...], known: str) -> Fault | None:
    """What is wrong with an agent's words, and what to tell it. Asked by the agent itself before it answers."""
    looked_up, counted = any(t.startswith(LOOKS) for t in tools), any(t.startswith("stats_") for t in tools)
    what = (SAFE if words.calls_it_safe(text) else DONE if words.claims_done(text, looked_up, counted) else NUMBERS if strange(text, known) else "")
    return Fault(what, SAY[what]) if what else None
