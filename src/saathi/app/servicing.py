"""Tells an admin of a regular service that is due: once when it comes near, once more when it is overdue."""
from agentkit.identity import Caller
from agentkit.messages import Outbound
from agentkit.storage import db
from saathi.app.repairs import day
from saathi.modules import assets, people, upkeep

MOST = 20                        # in one message; the others follow on the next round


async def remind(c, only: Caller | None = None) -> list[Outbound]:
    """`only`: they are writing to us just now, so what did not reach them is said again."""
    today, names = await db.today(c), {a.id: a.name for a in await assets.everything(c)}     # what has left is not here
    found = [p for p in await upkeep.untold(c, today, missed=only is not None) if p.asset in names][:MOST]
    to = [only] if only else await people.managers(c)
    if not found or not to:
        return []
    lines = [f"- {names[p.asset]}: {'overdue since' if p.due < today else 'due on'} {day(p.due)}" for p in found]
    text = "\n".join(["Regular service to arrange:", *lines, "When it is done, mark it on its page in the admin panel."])
    ids = [p.asset for p in found]
    await upkeep.told(c, found, today)
    return [Outbound(m.address, text, about={"service": ids}) for m in to]
