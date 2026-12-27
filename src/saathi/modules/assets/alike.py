"""Is it the same word?"""
from difflib import SequenceMatcher


def like_any(word: str, others) -> bool:
    return any(like(word, o) for o in others)


def like(a: str, b: str) -> bool:
    """The same word, one of many, or a small slip in a long one."""
    if a == b or (len(a) > 3 and a in (b + "s", b + "es")) or (len(b) > 3 and b in (a + "s", a + "es")):
        return True
    return min(len(a), len(b)) >= 5 and SequenceMatcher(None, a, b).ratio() >= 0.85
