"""Does it work now? From a person's own words, clause by clause. In doubt: None, and we ask again."""
import re

from agentkit.drafts import asking, split

NOT = set("not no nahi nahin nai illa isnt doesnt wont didnt never नहीं नही ಇಲ್ಲ".split())
CANNOT = set("agtilla aagtilla aagilla agilla bartilla ಆಗ್ತಿಲ್ಲ ಆಗಿಲ್ಲ".split())                   # "not" is inside the word
GOOD = set("working work works start starts starting started running run cooling fixed repaired fine good perfect okay chal chalu chennagide channagide theek thik sahi sari aytu "
           "चल चालू ठीक सही ಸರಿ ಆಯ್ತು ಚೆನ್ನಾಗಿದೆ".split())
BAD = set("broken bad same faulty kharab kharaab band problem problems issue dead noise noisy leaking haage haagee खराब बंद समस्या ಕೆಟ್ಟಿದೆ ಹಾಳಾಗಿದೆ".split())
UNSURE = set("but lekin magar aadre still will would should if maybe tomorrow kal naale after when until लेकिन ಆದರೆ".split())
NOW = set("still again same phir abhi innu matte अभी फिर ಇನ್ನೂ ಮತ್ತೆ".split())
FIRST_NO = set("no nahi nahin nai illa नहीं नही ಇಲ್ಲ".split())                                      # "nahi, abhi bhi band hai", with or without the comma
# In Kannada the work is "done": "kelasa maadtide". The verb alone says nothing, a noise is "done" too.
KANNADA = ((re.compile(r"\bkela?sa\s+ma{1,2}d\w*\s?(illa|alla|olla)\b|ಕೆಲಸ\s+ಮಾಡ\S*\s?(ಿಲ್ಲ|ಇಲ್ಲ|ಲ್ಲ)", re.IGNORECASE), "not working"),
           (re.compile(r"\bkela?sa\s+ma{1,2}d\w*t\w*\s?ide\b|ಕೆಲಸ\s+ಮಾಡ\S*(ತ|ತ್ತ)\S*ದೆ(?=\s|$|[।,.!])", re.IGNORECASE), "working"))
CLAUSE = re.compile(r"[,.;!\u0964\n]+")


def works(text: str) -> bool | None:
    if asking(text):
        return None
    for form, english in KANNADA:
        text = form.sub(english, text)
    said = [w for w in (_clause(split(part)) for part in CLAUSE.split(text)) if w is not None]
    if not said or False in said:
        return False if said else None
    first = set(split(CLAUSE.split(text)[0]))
    return None if UNSURE & set(split(text)) or (first and first <= NOT) else True      # "no, all is fine": which is it?


def was(text: str) -> bool:
    """A fault named beside a price is what they mended: "500, minor wire issue". Not if they say that it is there now."""
    return not set(split(text)) & (NOT | CANNOT | UNSURE | NOW)


def _clause(said: list[str]) -> bool | None:
    words = set(said)
    if words & CANNOT:
        return False
    no, good, bad = bool(words & NOT), bool(words & GOOD), bool(words & BAD)
    if bad:
        if said[0] in FIRST_NO and (said[0] != "no" or "still" in words) and not NOT & set(said[1:]):
            return False                                     # the "no" answers us: "nahi abhi bhi band hai"
        return no                                            # "koi problem nahi"
    return (not no) if good else None
