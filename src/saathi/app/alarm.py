"""The warning about a danger, and the word to the managers. It goes ahead of all other messages."""
from agentkit.identity import Caller
from agentkit.messages import Inbound, Outbound
from agentkit.storage import db, outbox
from saathi.app import hearing, peril
from saathi.modules import people


async def warn(me: Caller, m: Inbound, kind: str = "") -> str:
    """Once for each message, however often this runs. A second look may know better what it is: then they get the right advice too."""
    kind = kind or peril.kind(m.text)
    first, better = f"{m.id}:danger", f"{m.id}:danger:{kind}"
    says, did = peril.OWN[kind]
    async with db.tx(me.tenant) as c:
        await c.execute("select pg_advisory_xact_lock(hashtext(%s))", (first,))
        sent = {r["text"] for r in await db.rows(c, "select body ->> 'text' as text from outbound where source in (%s, %s)", first, better)}
        if not sent:
            await hearing.language(c, me, m.text, m.heard)
            news = f"{me.name} wrote about a possible danger: \"{m.text[:300]}\". {did} Please check now."
            others = [x for x in await people.managers(c) if x.id != me.id]
            await outbox.put(c, me.tenant, first, [Outbound(me.address, says), *(Outbound(x.address, news) for x in others)], urgent=True)
        elif says not in sent and kind != "danger":
            await outbox.put(c, me.tenant, better, [Outbound(me.address, says)], urgent=True)
    return says
