"""A question that nobody answered in time. Whoever was waiting for it is told: an action says how in `lapsed`."""
from agentkit.identity import Caller
from agentkit.module import Action, Gone
from agentkit.storage import db, outbox


async def tell(c, me: Caller, action: Action | None, draft: dict) -> None:
    """Once, when the last person who was asked has let it lapse. Not if somebody said yes or no, or it is done by now."""
    if not hasattr(action, "lapsed"):
        return
    answered = await db.one(c, "select 1 as yes from draft where key = %s and id <> %s and (state <> 'dropped' or not data ? 'lapsed') limit 1",
                            draft["key"], draft["id"])
    if answered or isinstance(await action.prepare(c, me, dict(draft["data"])), Gone):
        return
    await outbox.put(c, me.tenant, f"lapsed:{draft['id']}", await action.lapsed(c, me, draft["data"]))
