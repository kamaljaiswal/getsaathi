"""Is this message saying that the report which waits has the wrong one? The router is asked; two plain forms are also
read by code, because a missed correction lets a "yes" save the wrong thing."""
import re

from agentkit.graph import Turn
from agentkit.storage import db
from saathi.modules import assets

NOT_BEFORE = r"(?<!\w)(not|instead\s+of)\s+(the\s+)?{}(?!\w)"                        # "T2, not T1"
NOT_AFTER = r"(?<!\w){}\s+(nahi|nahin|nahee|alla|नहीं|ಅಲ್ಲ)\s*([,.;!]|$)"             # "T1 nahi, T2"
YES_BUT = re.compile(r"^\s*(yes|yeah|ok|okay|haan|ha|haudu|हाँ|हां|ಹೌದು)\W+(but|lekin|magar|aadre|adre|लेकिन|ಆದರೆ)\s+", re.IGNORECASE)
ONE_MORE = re.compile(r"\b(also|too|more|another|both|and|bhi|aur|kooda|kuda|innondu)\b|भी|ಕೂಡ")     # then it is an addition


async def read_by_code(turn: Turn) -> bool:
    text, draft = turn.message.text.lower(), turn.draft
    chosen = draft and draft.data.get("asset")
    if not chosen or "?" in text:
        return False
    async with db.tx(turn.me.tenant) as c:
        everything = await assets.everything(c)
    now = next((a for a in everything if a.id == chosen), None)
    if not now:
        return False
    if but := YES_BUT.match(text):                      # "yes but the one in the middle"
        rest = text[but.end():]
        if ONE_MORE.search(rest):
            return False
        found = assets.find(rest, everything) or [assets.pick(rest, [a for a in everything if _kind(a) == _kind(now)])]
        return len(found) == 1 and found[0] is not None and found[0].id != now.id
    names = [re.escape(n.lower()) for n in (now.name, now.tag, *now.also_called) if n]
    ruled_out = any(re.search(form.format(n), text) for n in names for form in (NOT_BEFORE, NOT_AFTER))
    return ruled_out and assets.names_another(turn.message.text, now, everything)


def _kind(a) -> str:
    """"Fan 1" and "Fan 2" are of one kind."""
    return re.sub(r"\s*\d+$", "", a.name.lower())
