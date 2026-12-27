"""Things told apart by a letter: "Lift A", "tower B". An "a" is also a small English word, so it counts only where it can be a name."""
import re

SMALL = {"a", "i"}
GOES_ON = set("""is isnt not has have was are and or at in on near stopped stops makes broken also bhi ka ki ke ko mein me nahi nahin band kharab
work agtilla aagtilla kelsa illa hogide kettide alli again too""".split())       # after "lift a" these begin what is said of it


def _words(text: str | None) -> list[str]:
    return re.findall(r"[^\W_]+", (text or "").replace("'", "").replace("’", ""))


def _pairs(a) -> set[tuple[str, str]]:
    """("lift", "a") for Lift A, and ("tower", "a") for where it is."""
    out = set()
    for text in (a.name, a.place, *a.also_called):
        words = [w.lower() for w in _words(text)]
        out |= {(x, y) for x, y in zip(words, words[1:]) if len(y) == 1 and y.isalpha()}
    return out


def meant(text: str, options: list) -> list:
    """Those whose letter they said, right beside the word it belongs to. Empty: they said none."""
    words, said = _words(text), set()
    for i, w in enumerate(words):
        if len(w) != 1 or not w.isalpha():
            continue
        after = words[i + 1].lower() if i + 1 < len(words) else ""
        small = w.lower() in SMALL
        if i and (not small or w == "A" or not after or w == "a" and after in GOES_ON):
            said.add((words[i - 1].lower(), w.lower()))
        if after and not small:
            said.add((after, w.lower()))                 # "the B lift"
    return [a for a in options if _pairs(a) & said]


def answer(text: str, options: list) -> list:
    """To "which one?" the letter alone is enough."""
    if found := meant(text, options):
        return found
    words = [w.lower() for w in _words(text)]
    letters = {w for w in words if len(w) == 1 and w.isalpha()} if len(words) <= 3 else set()
    if len(words) > 1:
        letters -= SMALL                                 # "a big one"
    return [a for a in options if {y for _, y in _pairs(a)} & letters]
