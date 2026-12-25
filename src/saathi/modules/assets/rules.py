"""Which one a person means. When in doubt, more than one comes back, and we ask."""
from dataclasses import dataclass
from difflib import SequenceMatcher

from agentkit.drafts import asking, split
from saathi.modules.assets.fillers import CORRECTS, DENIED, FILLER, PLACES, POINTS
from saathi.modules.assets.numbers import EITHER, LAST, digit, loosen, rows, said as numbers_in


@dataclass(frozen=True)
class Asset:
    id: int
    tag: str
    name: str
    place: str | None = None
    also_called: tuple[str, ...] = ()


BEFORE_A_PLACE = set("""by in on at near next behind beside under above below outside inside opposite between beyond over
upstairs downstairs to with along against""".split())
MANY = 5                         # more than this is a list, not a question


def find(words: str, assets: list[Asset], said: str = "") -> list[Asset]:
    """[] none, [one] sure, several: ask. `words` may come from a model, so `said`, the person's own, decides."""
    by_words = _best(words, assets, strict=True)
    if not said.strip():
        return by_words
    by_said = _best(said, assets, strict=False)
    if not words.strip():
        return by_said
    if not by_words:                                     # "the one near the door": a place alone; their whole sentence says of what
        return by_said if _only_a_place(words, assets) else []
    if by_said:
        quoted = len(split(words)) > 2 and words.lower().strip() in said.lower() and not EITHER & set(split(said))
        if len(by_words) == 1 and (quoted or _in_a_row(by_words[0], said)):      # quoted: of several things, their own words name one
            return by_words
        if len(by_said) == 1:
            return by_said if by_said[0] in by_words else _together(by_said, by_words, assets)
        if len(by_words) == 1 and by_words[0] in by_said and not EITHER & set(split(said)) and all(_spelled_out(a, said) for a in by_said):
            return by_words                              # "T1 and T3 both stopped": they named each, and this is about one
        both = [a for a in by_said if a in by_words]
        return both if len(both) > 1 else by_said        # the model chose one of several by itself
    if said.isascii():
        return []                                        # they never named it
    heard = {n for _, n, _ in numbers_in(loosen(split(said)))}      # another script: only its numbers can be compared with our names
    if len(by_words) == 1 and _own_numbers(by_words[0].name) and _own_numbers(by_words[0].name) <= heard:
        return by_words                                  # the number is theirs, not a guess of the model
    family = [a for a in assets if any(_core(a) == _core(b) for b in by_words)]
    sure = pick(said, family) if len(family) > 1 else None
    return [sure] if sure else family


def _spelled_out(a: Asset, text: str) -> bool:
    """Its tag, or its whole name with its number."""
    words = loosen(split(text))
    return _has_tag(a, words) or bool(_own_numbers(a.name)) and set(loosen(split(a.name))) <= set(words)


def _in_a_row(a: Asset, text: str) -> bool:
    """"Fan 1 and 2" names both."""
    return any(_own_numbers(a.name) & numbers and _like_any(before, _names(a) | {loosen(split(a.tag))[0]})
               for before, numbers in rows(loosen(split(text))))


def _only_a_place(text: str, assets: list[Asset]) -> bool:
    words = [PLACES.get(w, w) for w in loosen(split(text))]
    places = {w for a in assets for w in _place(a)}
    return any(w in places for w in words) and all(w in places | FILLER or digit(w) is not None for w in words)


def names_another(text: str, now: Asset, assets: list[Asset]) -> bool:
    """Do these words, meant for one machine, name another? Its tag or whole name does, or any word of it after a "no"."""
    words = loosen(split(text))
    others = [a for a in assets if a.id != now.id]
    if any(_has_tag(a, words) or set(loosen(split(a.name))) <= set(words) for a in others):
        return True
    return bool(words) and words[0] in CORRECTS and any(_core(a) != _core(now) for a in _best(text, others, strict=False))


def pick(text: str, options: list[Asset]) -> Asset | None:
    """The one of `options` this answer names, by number, tag, name or place. None if it names none or two."""
    words = loosen(split(text))
    if not words or "both" in words or words[0] in ("not", "none", "neither") or words[-1] in DENIED:
        return None
    words = [PLACES.get(w, w) for w in words]
    spots = _spots(words, options)
    known = {w for a in options for w in _all_words(a)} | FILLER | LAST | {words[i] for i, _, _ in numbers_in(words)}
    unknown = [w for w in words if w not in known and not _like_any(w, known)]
    if asking(text) and unknown:
        return None
    tagged = [a for a in options if _has_tag(a, words)]
    if tagged:
        return tagged[0] if len(tagged) == 1 else None
    shared = set.intersection(*(_all_words(a) for a in options)) if len(options) > 1 else set()
    hits = {a.id: len({w for w in _names(a) - shared if _like_any(w, words)}) + (0 if _place(a) <= shared else _where(a, words)) for a in options}
    top = max(hits.values(), default=0)
    by_word = {i for i, n in hits.items() if n == top and top}
    spots = [s for s in spots if words[s[0]] != "one" or not (by_word or unknown)]
    if len({n for _, n, _ in spots}) > 1 or len(unknown) > 3 and not by_word:
        return None
    by_number = _numbered(spots[0][1], spots[0][2], options) if spots else set()
    if LAST & set(words):
        by_number = {options[-1].id}
    if spots and not by_number:
        return None
    left = by_word & by_number if by_word and by_number else by_word or by_number
    return next((a for a in options if a.id in left), None) if len(left) == 1 else None


def which(options: list[Asset]) -> str:
    """One question in a sentence, with where each one is."""
    if not options or len(options) > MANY:
        return "Which machine is it?" if not options else "Which one is it? Tell me its number, or where it is."
    said = [label(a, options) for a in options]
    if len(said) == 1:
        return f"Do you mean {said[0]}?"
    return f"Which one: {', '.join(said[:-1])} or {said[-1]}?"


def label(a: Asset, among: list[Asset]) -> str:
    """Name and place. The tag too, if these do not tell it from another."""
    twin = any(b.id != a.id and (b.name.lower(), b.place) == (a.name.lower(), a.place) for b in among)
    name = f"{a.name} ({a.tag})" if twin else a.name
    if not a.place:
        return name
    first = a.place.split()[0].lower()
    return f"{name} {a.place}" if first in BEFORE_A_PLACE else f"{name} at {a.place}"


def _best(text: str, assets: list[Asset], strict: bool) -> list[Asset]:
    """Those that fit best. strict: a short name, so every word counts. Otherwise a sentence, full of other words."""
    words = [PLACES.get(w, w) for w in loosen(split(text))]
    if tagged := [a for a in assets if _has_tag(a, words)]:
        return tagged
    pairs = [x + y for x, y in zip(words, words[1:])]    # "wash room" for "washroom"
    fits = {a.id: _score(a, words, pairs, strict) for a in assets}
    family = [a for a in assets if fits[a.id]]
    if not family:
        return []
    near = {i for i, w in enumerate(words) if any(_like_any(w, _names(a)) for a in family)}
    spots = [(n, order) for i, n, order in _spots(words, family) if _beside(i, order, near, words)]
    if spots:
        numbered = set.union(*(_numbered(n, order, family, by_place=False) for n, order in spots))
        if numbered:
            family = [a for a in family if a.id in numbered]
        elif len(family) == 1:
            return []                                    # "the second one", and we have only one
    top = max(fits[a.id] for a in family)
    return [a for a in family if fits[a.id] == top]


def _score(a: Asset, words: list[str], pairs: list[str], strict: bool) -> int:
    """0: not this one. Its main word must be there; "hall" alone is not enough for the hall light."""
    here = {w for w in _names(a) if _like_any(w, words) or _like_any(w, pairs)}
    if not here:
        return 0
    if not here & _core(a):
        spoken = {i for i, w in enumerate(words) if _like_any(w, here)}
        points = any(i + 1 < len(words) and words[i + 1] in POINTS for i in spoken)
        other = [w for w in words if w not in FILLER and digit(w) is None and not _like_any(w, _all_words(a))]
        if other if strict else not (points or not other):
            return 0
    return 2 * len(here) + _where(a, words)


def _where(a: Asset, words: list[str]) -> int:
    """How much of its place they said. A number counts only with its neighbour: "floor 2", "second floor"."""
    plain = {w for w in _place(a) - _names(a) if not numbers_in([w]) and _like_any(w, words)}
    return len(plain) + len(_place_numbers([a]) & set(zip(words, words[1:])))


def _place_numbers(assets: list[Asset]) -> set[tuple[str, str]]:
    places = [loosen(split(a.place or "")) for a in assets]
    return {pair for p in places for pair in zip(p, p[1:]) if numbers_in([pair[0]]) or numbers_in([pair[1]])}


def _spots(words: list[str], assets: list[Asset]) -> list[tuple[int, int, bool]]:
    """The numbers that point at one of them, and not at where it is."""
    of_place = _place_numbers(assets)
    return [s for s in numbers_in(words) if not of_place & {tuple(words[s[0] - 1:s[0] + 1]), tuple(words[s[0]:s[0] + 2])}]


def _beside(i: int, order: bool, near: set[int], words: list[str]) -> bool:
    """A number right after a name, or after "number"; an order like "third" also before it. Never "two of them"."""
    j = i - 1
    while j >= 0 and words[j] in ("number", "no", "nambar", "नंबर", "ನಂಬರ್"):
        j -= 1
    if j in near:
        return True
    k = i + 1
    while order and k < len(words) and words[k] in POINTS | {"number"}:
        k += 1
    return order and k in near


def _numbered(n: int, order: bool, options: list[Asset], by_place: bool = True) -> set[int]:
    """Number n by name, else by tag. An order like "third" may also mean the place in the question; if that differs, both."""
    in_names = any(_own_numbers(a.name) for a in options)
    out = {a.id for a in options if n in _own_numbers(a.name if in_names else a.tag)}
    if by_place and (order or not in_names) and 1 <= n <= len(options):
        out.add(options[n - 1].id)
    return out


def _together(first: list[Asset], second: list[Asset], assets: list[Asset]) -> list[Asset]:
    return [a for a in assets if a in first or a in second]


def _own_numbers(text: str) -> set[int]:
    return {n for w in loosen(split(text)) if (n := digit(w)) is not None}


def _names(a: Asset) -> set[str]:
    return {w for text in (a.name, *a.also_called) for w in loosen(split(text)) if digit(w) is None} - FILLER


def _place(a: Asset) -> set[str]:
    return set(loosen(split(a.place or ""))) - FILLER


def _all_words(a: Asset) -> set[str]:
    return _names(a) | _place(a) | {str(n) for n in _own_numbers(a.name)}


def _core(a: Asset) -> set[str]:
    """The word that says what it is: the last of each name that is not a number, a letter or its place."""
    out = set()
    for text in (a.name, *a.also_called):
        words = [w for w in loosen(split(text)) if digit(w) is None and w not in FILLER]
        plain = [w for w in words if len(w) > 1 and w not in _place(a)] or words
        out |= set(plain[-1:])
    return out


def _has_tag(a: Asset, words: list[str]) -> bool:
    tag = loosen(split(a.tag))
    return bool(tag) and not (len(tag) == 1 and digit(tag[0]) is not None) and any(
        words[i:i + len(tag)] == tag for i in range(len(words)))


def _like_any(word: str, others) -> bool:
    return any(_like(word, o) for o in others)


def _like(a: str, b: str) -> bool:
    """The same word, one of many, or a small slip in a long one."""
    if a == b or (len(a) > 3 and a in (b + "s", b + "es")) or (len(b) > 3 and b in (a + "s", a + "es")):
        return True
    return min(len(a), len(b)) >= 5 and SequenceMatcher(None, a, b).ratio() >= 0.85
