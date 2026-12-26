"""Is this message saying that the report which waits has the wrong one? The router is asked; two plain forms are also
read by code, because a missed correction lets a "yes" save the wrong thing."""
import re

from agentkit import drafts
from agentkit.graph import Turn
from agentkit.messages import Outbound
from agentkit.storage import db
from saathi.app.questions import about_draft
from saathi.modules import assets

NOT_BEFORE = r"(?<!\w)(not|instead\s+of)\s+(the\s+)?{}(?!\w)"                        # "T2, not T1"
NOT_AFTER = r"(?<!\w){}\s+(nahi|nahin|nahee|alla|नहीं|ಅಲ್ಲ)\s*([,.;!]|$)"             # "T1 nahi, T2"
YES_BUT = re.compile(r"^\s*(yes|yeah|ok|okay|haan|ha|haudu|हाँ|हां|ಹೌದು)\W+(but|lekin|magar|aadre|adre|लेकिन|ಆದರೆ)\s+", re.IGNORECASE)
NOTHING_ELSE = (re.compile(r"^\W*(?P<this>[^,.;]+?)\W+(not|instead\s+of)\s+(the\s+)?(?P<that>[^,.;]+?)\W*$"),            # the whole message is "T2, not T3"
                re.compile(r"^\W*(?P<that>[^,.;]+?)\s+(nahi|nahin|nahee|alla|नहीं|ಅಲ್ಲ)\W+(?P<this>[^,.;]+?)\W*$"))
ONE_MORE = re.compile(r"\b(also|too|more|another|both|and|bhi|aur|kooda|kuda|innondu)\b|भी|ಕೂಡ")     # then it is an addition


async def about(turn: Turn) -> str:
    """What this message is about while a draft waits. "unclear": we have said what we do not understand."""
    found = await read_by_code(turn)
    if isinstance(found, Outbound):
        turn.out.append(found)
        return "unclear"
    return "correction" if found else about_draft(turn.likely["answers"])


async def read_by_code(turn: Turn) -> bool | Outbound:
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
    for form in NOTHING_ELSE:                            # "T2, not T3", but the hall one waits: we ask, and drop nothing
        if (said := form.match(text)) and not ONE_MORE.search(text):
            this, that = (assets.find(said[x], everything) for x in ("this", "that"))
            if len(this) == len(that) == 1 and len({this[0].id, that[0].id, now.id}) == 3:
                return Outbound(turn.me.address, f"I am asking about {now.name}, not {that[0].name}. If {this[0].name} has a problem too, tell me what is wrong with it.")
    names = [re.escape(n.lower()) for n in (now.name, now.tag, *now.also_called) if n]
    if assets.named_instead(text, now, everything) and not ONE_MORE.search(text):       # "no, T2"
        return True
    ruled_out = any(re.search(form.format(n), text) for n in names for form in (NOT_BEFORE, NOT_AFTER))
    return ruled_out and assets.names_another(turn.message.text, now, everything)


async def by_itself(c, turn: Turn) -> bool:
    """They named the right one and nothing else, and the agent began nothing: then code does it. Else a "yes" would save the wrong one."""
    me, wrong, text = turn.me, turn.draft, turn.message.text
    field = getattr(drafts.ACTIONS[wrong.action], "thing", None)         # where this kind of draft keeps the name
    everything = await assets.everything(c)
    now = next((a for a in everything if a.id == wrong.data.get("asset")), None)
    right = field and now and not ONE_MORE.search(text.lower()) and assets.named_instead(text, now, everything)
    if not right:
        return False
    await drafts.start(c, me, wrong.action, {field: right.name, "said": text})
    return await drafts.replace_with_new(c, me, wrong)


def _kind(a) -> str:
    """"Fan 1" and "Fan 2" are of one kind."""
    return re.sub(r"\s*\d+$", "", a.name.lower())
