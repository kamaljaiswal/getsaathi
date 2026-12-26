"""How a message looks on a small screen: what it is about in bold, its question apart, a list with points.

Done last, on the words as they go out, so it is the same for every agent and every language. It adds marks and line
breaks and changes no word. A mark is only set where WhatsApp shows it: *bold* touches no letter on its outside."""
import re

SHORT = 60                       # letters; a shorter message stays in one piece
QUOTE = re.compile(r'"[^"]*"')
STOP = r"(?<=[.!।۔])"
LAST_QUESTION = re.compile(STOP + r"[ ]+(?=[^.!।۔?？؟\n]+[?？؟]\s*$)")
POINT = re.compile(r"^\s*(?:[-•*]|\d{1,2}[.)])\s+")
HEADING = re.compile(r"^[^.!?।]{1,60}[:：]$")


def look(text: str, things: set[str] = frozenset()) -> str:
    """`things`: the names on record, so that the one it is about can stand out."""
    text = re.sub(r"\*\*(.+?)\*\*", r"*\1*", text.strip())          # a model's own bold
    text = re.sub(r"(?m)^#+\s*", "", text)
    lines = [line.rstrip() for line in text.split("\n")]
    if sum(bool(line) for line in lines) >= 3 or any(HEADING.match(line) for line in lines[:-1]):
        return _list(lines, things)
    if len(text) < SHORT:
        return _bold(text, things)
    text = LAST_QUESTION.sub("\n\n", text)
    if about := _opens(text, things):                    # "Pump 3: noisy. It is under ..." is two things to know
        text = text[:len(about)] + re.sub(STOP + r"[ ]+", "\n", text[len(about):], count=1)
    return _bold(text, things)


def _list(lines: list[str], things: set[str]) -> str:
    """Headings in bold, a point before each line under them. A last question or a closing sentence stands apart."""
    out = []
    begun = False
    for i, line in enumerate(lines):
        if not line:
            continue
        plain = POINT.sub("", line)
        if HEADING.match(plain) and (i + 1 < len(lines)):
            out += ([""] if out else []) + [plain if "*" in plain else f"*{plain}*"]
            begun = True
        elif not begun and i == 0 and not POINT.match(line) and not _opens(line, things):
            out.append(_bold(line, things))              # a sentence before the list
        elif plain == line and i == len(lines) - 1 and re.search(r"[.!?।۔？؟]$", line) and not _opens(line, things) and ":" not in line:
            out += ["", line]
        else:
            name = _opens(plain, things)
            out.append("- " + (f"*{name}*{plain[len(name):]}" if name else plain))
            begun = True
    return "\n".join(out)


def _opens(text: str, things: set[str]) -> str:
    """The thing this line starts with, if a colon follows: "Pump 3: noisy", "Pump 3 (noisy): ..."."""
    return next((text[:len(n)] for n in sorted(things, key=len, reverse=True)
                 if text.lower().startswith(n.lower()) and re.match(r"(\s*\([^)]*\))?[:：]", text[len(n):])), "")


def _bold(text: str, things: set[str]) -> str:
    """The first thing it names. What somebody wrote, in quotes, stays as it is."""
    if "*" in text or not things:
        return text
    quoted = [m.span() for m in QUOTE.finditer(text)]
    names = "|".join(re.escape(n) for n in sorted(things, key=len, reverse=True))
    for m in re.finditer(rf"(?<!\w)(?:{names})(?!\w)", text, re.IGNORECASE):
        after = text[m.end():m.end() + 1]
        if not any(a <= m.start() < b for a, b in quoted) and not (after and re.match(r"[\u0900-\u0dff\u200c\u200d]", after)):
            return f"{text[:m.start()]}*{m.group()}*{text[m.end():]}"
    return text
