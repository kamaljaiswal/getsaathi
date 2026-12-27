"""Only a place, and we asked nothing: they say again where something is kept. No agent, for one would add a new thing there."""
from agentkit.graph import Turn
from agentkit.storage import db, outbox
from saathi.modules import assets

MANY = 3                         # more names than this are a list


async def known(turn: Turn) -> str | None:
    """What is on record at that place. None: it is no place we know, or it answers a question of ours."""
    place = assets.tidy(turn.message.text).lower()
    if not place:
        return None
    async with db.tx(turn.me.tenant) as c:
        there = [a.name for a in await assets.everything(c) if (a.place or "").lower() == place]
        if not 1 <= len(there) <= MANY or await outbox.asked(c, turn.me.address):
            return None
    names = f"{', '.join(there[:-1])} and {there[-1]}" if there[1:] else there[0]
    return f"On record there: {names}. What do you need for {'them' if there[1:] else 'it'}?"
