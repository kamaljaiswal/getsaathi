"""How one is named to a person: in a question, before a yes, and to whoever repairs it."""
from dataclasses import replace

from saathi.modules.assets.rules import Asset

BEFORE_A_PLACE = set("""by in on at near next behind beside under above below outside inside opposite between beyond over
upstairs downstairs to with along against""".split())
MANY = 5                         # more than this is a list, not a question


def which(options: list[Asset]) -> str:
    """One question in a sentence, with what tells them apart."""
    if not options or len(options) > MANY:
        return "Which one is it?" if not options else "Which one is it? Tell me its ID or its name."
    said = [_told_apart(a, options) for a in options]
    if len(said) == 1:
        return f"Do you mean {said[0]}?"
    return f"Which one: {', '.join(said[:-1])} or {said[-1]}?"


def in_full(a: Asset) -> str:
    """For whoever has to repair it: "Pump 3 (P3, AquaPure X9)"."""
    return f"{a.name} ({', '.join(x for x in (a.tag, a.model) if x)})"


def _told_apart(a: Asset, among: list[Asset]) -> str:
    """Its ID, the model if theirs differ, and where it is if we know."""
    name = in_full(a if len({b.model for b in among}) > 1 else replace(a, model=None))
    return f"{name}{label(a, [a]).removeprefix(a.name)}"


def label(a: Asset, among: list[Asset]) -> str:
    """Name and place. The tag too, if these do not tell it from another."""
    twin = any(b.id != a.id and (b.name.lower(), b.place) == (a.name.lower(), a.place) for b in among)
    name = f"{a.name} ({a.tag})" if twin else a.name
    if not a.place:
        return name
    first = a.place.split()[0].lower()
    return f"{name} {a.place}" if first in BEFORE_A_PLACE else f"{name} at {a.place}"
