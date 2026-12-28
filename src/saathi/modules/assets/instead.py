"""A correction so short that it is only a name; and what shows somebody that the one we took is wrong."""
import re

from agentkit.drafts import split
from saathi.modules.assets.fillers import CORRECTS, DENIED, FILLER
from saathi.modules.assets.numbers import digit, loosen
from saathi.modules.assets.queries import Asset
from saathi.modules.assets.saying import label


def named_instead(text: str, now: Asset, assets: list[Asset]) -> Asset | None:
    """"No, T2", "nahi, fan 2 wala": a word that corrects, one other name or tag, and nothing else."""
    words = loosen(split(text))
    if len(words) < 2 or words[0] not in CORRECTS or "not" in words or words[-1] in DENIED:      # "not T2" does not mean T2
        return None
    rest = {w for w in words if w not in CORRECTS | FILLER}
    others = [a for a in assets if a.id != now.id]
    hit = [a for a in others if any(name and name <= set(words) and rest <= name for name in (
        set(loosen(split(a.tag))), set(loosen(split(a.name))), set(loosen(split(a.tag))) | set(loosen(split(a.name)))))]
    hit = hit or [a for a in others if _in_short(a, rest)]
    return hit[0] if rest and len(hit) == 1 else None


def _in_short(a: Asset, rest: set[str]) -> bool:
    """"Bike 1" for "Exercise bike 1": its number, and a word of its name. A number alone may count something."""
    numbers = {w for w in rest if digit(w) is not None}
    return bool(numbers) and rest > numbers and any(
        rest <= name and numbers == {w for w in name if digit(w) is not None} for name in (set(loosen(split(n))) for n in (a.name, *a.also_called)))


def where(a: Asset, assets: list[Asset]) -> str:
    """"It is near the door." To see before a yes that it is the right one. The tag too, if another of its kind stands there."""
    place = label(a, [a]).removeprefix(a.name).strip()
    alike = any(b.id != a.id and b.place == a.place and _kind(b) == _kind(a) for b in assets)
    made = f"It is the {a.model}." if a.model and not place else ""
    return " ".join(x for x in (f"It is {place}." if place else made, f"Its ID is {a.tag}." if alike else "") if x)


def _kind(a: Asset) -> str:
    """"Fan 1" and "Fan 2" are of one kind."""
    return re.sub(r"\s*\d+$", "", a.name.lower())
