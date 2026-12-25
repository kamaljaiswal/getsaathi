"""Reading what a person wrote: its small words, and whether it is a question. For the `read` of an action, and the rules it uses."""
import re

_HELPERS = set("is are was were does did can could will would should has have".split())
_ASK_FIRST = set("what who whose why how which".split())
_ASK_ANYWHERE = set("""kya kab kaun kahan kitna kitne kitni kyun kyon kaise yavaga yaavaga yaru yaaru yenu enu elli yake yaake
eshtu hege ideya ideyaa idya क्या कब कौन कहाँ कितना कितने क्यों कैसे ಯಾವಾಗ ಯಾರು ಏನು ಎಲ್ಲಿ ಯಾಕೆ ಎಷ್ಟು ಹೇಗೆ ಇದೆಯಾ""".split())


def split(text: str) -> list[str]:
    """Small words without punctuation. Not \\w, which breaks Indian scripts at their vowel signs."""
    text = re.sub("['\u2018\u2019\u200b-\u200d]", "", text.lower())
    return re.findall("[^\\s!-/:-@\\[-`{-~\u0964\u2026\u201c\u201d\u2013\u2014]+", text)


def asking(text: str) -> bool:
    """Is this a question of their own? "Is leaking" and "when I press start it beeps" are not."""
    words = split(text)
    if "?" in text or _ASK_ANYWHERE & set(words):
        return True
    first, second = [*words, "", ""][:2]
    if first in _ASK_FIRST or (first in ("when", "where") and second in _HELPERS):
        return True
    if first == "do":            # also "two" in Hindi
        return second in ("i", "we", "you", "they", "the")
    return first in _HELPERS and second != "" and not second.endswith(("not", "ing", "ed", "en"))
