"""Which paper covers a repair, and how to say it. We never say that a repair is free."""
from dataclasses import dataclass, replace
from datetime import date

from agentkit.drafts import split
from saathi.modules.vendors import Vendor

KINDS = {"warranty": "warranty", "amc": "AMC"}       # in this order: a warranty first
SMALL = set("the a an of and".split())


@dataclass(frozen=True)
class Contract:
    id: int
    asset: int
    vendor: int
    kind: str                    # warranty | amc
    starts: date | None
    ends: date
    parts: dict                  # {"motor": true, "belt": false}
    covers_rest: bool | None     # None: the paper does not say
    exclusions: str | None
    file: int | None = None      # the photo of the paper


@dataclass(frozen=True)
class Decision:
    answer: str                  # covered | unsure | choose | none
    contract: Contract | None = None        # with "none": the paper that leaves this part out
    vendor: Vendor | None = None
    options: tuple[Vendor, ...] = ()        # with "choose": those whose papers cover it equally
    today: date | None = None               # the day it was decided, to word the dates
    ended: Contract | None = None           # with "none": nothing is in force, but this one was; `vendor` gave it


def judge(k: Contract, part: str | None) -> str:
    """What one paper says about this part, or about the whole thing if no part is named: covered, unsure or none."""
    listed = named_part(part, k.parts)
    if listed:
        return "covered" if k.parts[listed] else "none"
    if part and (set(split(part)) - SMALL) & set(split(k.exclusions or "")):
        return "unsure"
    if k.covers_rest:
        return "covered"
    if k.covers_rest is False and part:
        return "none"
    return "unsure"


def choose(contracts: list[Contract], vendors: dict[int, Vendor], part: str | None, today: date) -> Decision:
    """The first kind of paper that covers it; else one that may; else none. `contracts` are those in force today."""
    contracts = contracts if part else [_besides(k, contracts) for k in contracts]
    for wanted in ("covered", "unsure"):
        for kind in KINDS:
            fit = [k for k in contracts if k.kind == kind and judge(k, part) == wanted]
            fit.sort(key=lambda k: (k.ends, k.id), reverse=True)
            who = list(dict.fromkeys(k.vendor for k in fit))
            if len(who) > 1:
                return Decision("choose", fit[0], None, tuple(vendors[v] for v in who), today)
            if fit:
                return Decision(wanted, fit[0], vendors[who[0]], today=today)
    left_out = next((k for kind in KINDS for k in contracts if k.kind == kind), None)
    return Decision("none", left_out, vendors[left_out.vendor] if left_out else None, today=today)


def lapsed(d: Decision, contracts: list[Contract], vendors: dict[int, Vendor], today: date) -> Decision:
    """"No warranty" is not the whole truth when one has ended: say which was the last. It covers nothing."""
    over = [k for k in contracts if k.ends < today]
    if d.answer != "none" or d.contract or not over:
        return d
    last = max(over, key=lambda k: (k.ends, k.covers_rest is not False, k.id))
    return replace(d, vendor=vendors[last.vendor], ended=last, today=today)


def _besides(k: Contract, all_: list[Contract]) -> Contract:
    """A part that it leaves out is not "left out" while a period of its own still covers it."""
    own = {p for o in all_ if o.covers_rest is False and (o.vendor, o.kind) == (k.vendor, k.kind) for p, yes in o.parts.items() if yes}
    return replace(k, parts={p: yes for p, yes in k.parts.items() if yes or p not in own}) if own else k


def phrase(d: Decision, part: str | None) -> str:
    """One or two sentences for a person."""
    k = d.contract
    if d.answer == "choose":
        names = [v.name for v in d.options]
        return f"It is under {KINDS[k.kind]} with {', '.join(names[:-1])} and {names[-1]}."
    if d.ended:
        return f"{d.vendor.name}'s {KINDS[d.ended.kind]} ended on {day(d.ended.ends, None)}. I found no warranty or AMC in force for it."
    if not k:
        return "I found no warranty or AMC for it."
    paper = f"{d.vendor.name}'s {KINDS[k.kind]}"
    until = f"{paper} until {day(k.ends, d.today)}"
    listed = named_part(part, k.parts)
    if d.answer == "none":
        return f"It is under {until}, but that does not include {the(listed or part)}."
    if d.answer == "unsure":
        what = the(listed or part) if part else "this repair"
        return f"It is under {until}, but I am not sure that it includes {what}. {d.vendor.name} will have to come and check, and there may be a charge."
    if listed:
        return f"It is under {until}, and that includes {the(listed)}."
    out = [the(p) for p, yes in k.parts.items() if not yes]
    if k.exclusions:
        out.append(k.exclusions.strip().rstrip("."))
    return f"It is under {until}{', except ' + _list(out) if out else ''}."


def named_part(text: str | None, parts: dict) -> str | None:
    """The part of the paper that these words name: "the belt is torn" names "belt"."""
    words = {w.removesuffix("s") for w in split(text or "")}
    fit = [p for p in parts if {w.removesuffix("s") for w in split(p)} - SMALL <= words]
    if not fit:                                          # the paper says "running belt", people say "belt"
        fit = [p for p in parts if split(p) and split(p)[-1].removesuffix("s") in words]
    return max(fit, key=len, default=None)


def day(d: date, today: date | None) -> str:
    """"30 June". With the year, unless it is this year or within two months."""
    near = today is not None and (d.year == today.year or 0 <= (d - today).days <= 60)
    return f"{d.day} {d:%B}" if near else f"{d.day} {d:%B %Y}"


def the(part: str) -> str:
    return part if part.lower().startswith(("the ", "all ", "any ")) else f"the {part}"


def _list(words: list[str]) -> str:
    return words[0] if len(words) == 1 else f"{', '.join(words[:-1])} and {words[-1]}"
