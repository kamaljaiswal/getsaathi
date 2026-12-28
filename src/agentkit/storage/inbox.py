"""Messages that came in. Kept before they are answered, so a restart loses none."""
import logging
from dataclasses import asdict
from datetime import datetime
from typing import Awaitable, Callable

from psycopg.types.json import Jsonb

from agentkit.messages import Inbound, Outbound
from agentkit.storage import db, outbox

TRIES = 3
SORRY = "I could not do this. Please send it again."
log = logging.getLogger(__name__)

# The oldest message whose sender has no older one waiting. If another worker holds that older one, it is still
# waiting, so this sender is left alone. Real people go before the visitors of made-up places.
NEXT = """
select id, payload, attempts from inbound i where processed_at is null
  and not exists (select 1 from inbound older
                  where older.sender = i.sender and older.processed_at is null and older.seq < i.seq)
  and not (%s and starts_with(i.sender, 'web:'))
order by starts_with(i.sender, 'web:'), seq limit 1 for update skip locked"""


async def add(m: Inbound) -> bool:
    """False if we have seen it before: channels send the same message twice."""
    async with db.tx() as c:
        return await db.one(c, "insert into inbound (id, sender, payload) values (%s, %s, %s)"
                               " on conflict (id) do nothing returning id", m.id, m.sender, Jsonb(asdict(m))) is not None


async def idle() -> bool:
    """Nothing is waiting or being handled."""
    async with db.tx() as c:
        return await db.one(c, "select 1 from inbound where processed_at is null limit 1") is None


async def last_word(c, sender: str) -> datetime | None:
    """When they last wrote to this place. One number may work for several: a message belongs to the place that answered it."""
    return (await db.one(c, "select max(i.created_at) as at from inbound i where i.sender = %s and exists (select 1 from outbound o"
                            " where o.source = i.id and o.tenant = current_setting('app.tenant')::int)", sender))["at"]


async def spoke(c, sender: str, source: str) -> bool:
    """Does `source` answer a voice note, or a button tapped after one? No longer, once they have sent something new."""
    found = await db.one(c, """select (select last.payload ->> 'kind' from inbound last where last.sender = i.sender and last.seq <= i.seq
        and last.payload ->> 'kind' <> 'tap' order by last.seq desc limit 1) = 'voice'
        and not exists (select 1 from inbound newer where newer.sender = i.sender and newer.seq > i.seq) as yes
        from inbound i where i.sender = %s and (i.id = %s or starts_with(%s, i.id || ':'))""", sender, source, source)
    return bool(found and found["yes"])


async def run_one(handle: Callable[[Inbound], Awaitable[list[Outbound]]], real: bool = False) -> bool:
    """Handle one message, holding its row meanwhile. False if there is nothing to do. `real`: leave the visitors' to other workers."""
    async with db.tx() as c:
        row = await db.one(c, NEXT, real)
        if not row:
            return False
        m, tries = Inbound(**row["payload"]), row["attempts"] + 1
        if not await _answered(c, m):                    # else we stopped between saving and marking it
            try:
                replies = await handle(m)
                async with c.transaction():              # a reply that cannot be kept counts as a failed try
                    await outbox.put(c, None, m.id, replies)
            except Exception:
                log.exception("message %s failed, try %s", m.id, tries)
                await c.execute("update inbound set attempts = %s where id = %s", (tries, m.id))
                if not await _answered(c, m):            # else its change is saved, and "send it again" would be wrong
                    if tries < TRIES:
                        return True
                    await outbox.put(c, None, m.id, [Outbound(m.sender, SORRY)])
        await c.execute("update inbound set processed_at = now() where id = %s", (m.id,))
        return True


async def _answered(c, m: Inbound) -> bool:
    return await db.one(c, "select 1 from outbound where source = %s limit 1", m.id) is not None
