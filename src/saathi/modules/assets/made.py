"""Told apart by what is written on it: its company and model, "the AquaPure one", "X9"; and by an ID that belongs to something else."""
import re

from agentkit.drafts import split
from saathi.modules.assets.alike import like_any
from saathi.modules.assets.fillers import FILLER

CODE = re.compile(r"(?=.*[^\W\d_])(?=.*\d)")          # letters and digits in one word: "x9"
ID = re.compile(r"([a-z]{1,4})\d{1,3}")
NOT_AN_ID = {"no", "nr", "num", "nos"}


def by_model(text: str, assets: list) -> list:
    """Of these, the ones whose company or model they said. The fuller the better: "AquaPure X9" is not "AquaPure X7"."""
    words = set(split(text))
    hits = {a.id: len({w for w in _words(a) if w in words}) for a in assets}
    top = max(hits.values(), default=0)
    return [a for a in assets if top and hits[a.id] == top]


def by_model_alone(text: str, assets: list, strict: bool) -> list:
    """They said no name at all. Then only a company or a code counts, for "steel" and "door" may mean anything."""
    words = split(text)
    sure = {w for a in assets for i, w in enumerate(_words(a)) if CODE.match(w) or i == 0 and len(w) >= 5}
    if not sure & set(words) or strict and set(words) - FILLER - {w for a in assets for w in _words(a)}:
        return []
    return by_model(" ".join(w for w in words if w in sure), assets)


def id_of_another(text: str, known: set[str]) -> bool:
    """"CB2" said of three pumps is no "2"."""
    return any((m := ID.fullmatch(w)) and m[1] not in NOT_AN_ID | FILLER and not like_any(m[1], known) for w in split(text))


def _words(a) -> list[str]:
    return [w for w in split(a.model or "") if len(w) > 1 and not w.isdecimal() and w not in FILLER]
