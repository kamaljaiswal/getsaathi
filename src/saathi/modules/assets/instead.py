"""A correction so short that it is only a name."""
from agentkit.drafts import split
from saathi.modules.assets.fillers import CORRECTS, DENIED, FILLER
from saathi.modules.assets.numbers import loosen
from saathi.modules.assets.queries import Asset


def named_instead(text: str, now: Asset, assets: list[Asset]) -> Asset | None:
    """"No, T2", "nahi, fan 2 wala": a word that corrects, one other whole name or tag, and nothing else."""
    words = loosen(split(text))
    if len(words) < 2 or words[0] not in CORRECTS or "not" in words or words[-1] in DENIED:      # "not T2" does not mean T2
        return None
    rest = {w for w in words if w not in CORRECTS | FILLER}
    hit = [a for a in assets if a.id != now.id and any(name and name <= set(words) and rest <= name for name in (
        set(loosen(split(a.tag))), set(loosen(split(a.name))), set(loosen(split(a.tag))) | set(loosen(split(a.name)))))]
    return hit[0] if rest and len(hit) == 1 else None
