"""Messages to send. Saved together with the change they are about, then sent one by one."""
import logging
from datetime import datetime, timedelta
from typing import Awaitable, Callable

from psycopg.types.json import Jsonb

from agentkit.channels.base import Channel
from agentkit.messages import Button, Outbound, Receipt
from agentkit.storage import db

TRIES = 5
STUCK = timedelta(minutes=5)     # "sending" for longer than this: we stopped in the middle
URGENT_AN_HOUR = 30              # for one place: past this somebody is flooding, and its messages wait their turn
Say = Callable[..., Awaitable[Outbound]]              # (tenant, message, urgent): in their language
Sent = Callable[[int | None, Outbound, str], None]   # (tenant, message as they read it, source)
Lost = Callable[..., Awaitable[list[Outbound]]]      # (c, message, certain)
log = logging.getLogger(__name__)

# The oldest that is due, but never ahead of an older one to the same person. A danger warning waits for nobody,
# and real people go before the visitors of made-up places.
NEXT = """
update outbound set state = 'sending', attempts = attempts + 1, changed_at = now()
where id = (select id from outbound o where state = 'queued' and next_try_at <= now()
              and split_part(recipient, ':', 1) = any(%s)
              and (urgent or not exists (select 1 from outbound older where older.recipient = o.recipient and older.id < o.id
                              and older.state in ('queued', 'sending')))
            order by urgent desc, starts_with(recipient, 'web:'), id limit 1 for update skip locked)
returning id, tenant, source, recipient, body, about, attempts, urgent"""


async def put(c, tenant: int | None, source: str, messages: list[Outbound], urgent: bool = False, after: int = 0) -> None:
    """Numbers follow what `source` already has. `after`: seconds to wait first, in which it can be taken back."""
    if not messages:
        return
    if urgent:                       # still sent, only no longer ahead of everybody else's
        ahead = await db.one(c, "select count(*) as n from outbound where urgent and tenant = %s"
                                " and changed_at > now() - interval '1 hour'", tenant)
        urgent = ahead["n"] < URGENT_AN_HOUR
    last = (await db.one(c, "select coalesce(max(n), 0) as n from outbound where source = %s", source))["n"]
    for n, m in enumerate(messages, last + 1):
        body = {"text": m.text, "english": m.english, "buttons": [{"id": b.id, "title": b.title} for b in m.buttons]}
        await c.execute("insert into outbound (tenant, source, n, recipient, body, about, urgent, next_try_at)"
                        " values (%s, %s, %s, %s, %s, %s, %s, now() + make_interval(secs => %s))",
                        (tenant, source, n, m.to, Jsonb(body), Jsonb(m.about), urgent, after))


async def take_back(c, tenant: int, source: str) -> bool:
    """These will never go out, if not one of them has yet. Else nothing is changed. The rows stay, as proof."""
    found = await db.rows(c, "select id, state, attempts from outbound where tenant = %s and source = %s for update", tenant, source)
    if not found or any(r["state"] != "queued" or r["attempts"] for r in found):
        return False
    await c.execute("update outbound set state = 'failed', error = 'taken back', changed_at = now() where id = any(%s)", ([r["id"] for r in found],))
    return True


async def last_about(c, to: str) -> dict:
    """What we last wrote to them about. A polite line about nothing does not hide it."""
    found = await db.one(c, "select about from outbound where recipient = %s and about <> '{}' and state <> 'failed'"
                            " order by id desc limit 1", to)
    return found["about"] if found else {}


async def requests(c, tenant: int, key: str, to: list[str]) -> dict[str, dict]:
    """What became of the last request to one of these about each `key`: state, error, and when that was."""
    found = await db.rows(c, "select distinct on (what) what, state, error, changed_at from (select about ->> %s as what, * from outbound where tenant = %s"
                             " and recipient = any(%s) and about ? 'request') o where what is not null order by what, id desc", key, tenant, to)
    return {r["what"]: r for r in found}


async def asked(c, to: str) -> bool:
    """Was the last thing we wrote to them a question?"""
    last = await db.one(c, "select body ->> 'text' as text from outbound where recipient = %s order by id desc limit 1", to)
    return bool(last and "?" in (last["text"] or ""))


async def from_others(c, tenant: int, to: str, since: datetime | None = None) -> list[str]:
    """What reached them in the last day that answers nothing they wrote: a request, a vendor's news, a reminder. Oldest first. `since`: nothing older than this."""
    found = await db.rows(c, "select body ->> 'text' as text from outbound o where tenant = %s and recipient = %s and state <> 'failed'"
                             " and changed_at > greatest(now() - interval '1 day', %s::timestamptz) and not exists (select 1 from inbound i where i.sender = o.recipient"
                             " and (o.source = i.id or starts_with(o.source, i.id || ':'))) order by id desc limit 3", tenant, to, since)
    return [r["text"] for r in reversed(found)]


async def last_place(c, to: str, message: str) -> int | None:
    """Whose message had they got last when they wrote this one?"""
    last = await db.one(c, "select tenant from outbound where recipient = %s and tenant is not null and sent_at"
                           " <= coalesce((select created_at from inbound where id = %s), now()) order by sent_at desc, id desc limit 1", to, message)
    return last["tenant"] if last else None


async def had_seen(c, to: str, about: dict, message: str) -> bool:
    """Was this the last thing they got before they wrote? Else an "ok" may be to an alarm or some other news."""
    last = await db.one(c, "select about @> %s as this from outbound where recipient = %s and sent_at"
                           " <= coalesce((select created_at from inbound where id = %s), now()) order by sent_at desc, id desc limit 1",
                        Jsonb(about), to, message)
    return bool(last and last["this"])


async def became(got: Receipt, lost: Lost | None = None) -> None:
    """The channel tells later what became of a message. News may come late or twice: it never goes back a step."""
    async with db.tx() as c:
        row = await db.one(c, "select id, tenant, recipient, body, about from outbound where external_id = %s", got.id)
    if not row:
        return
    before = {"delivered": ["accepted", "unknown"], "read": ["accepted", "unknown", "delivered"], "failed": ["accepted", "unknown"]}[got.state]
    async with db.tx(row["tenant"]) as c:
        moved = await db.one(c, "update outbound set state = %s, error = %s, changed_at = now() where id = %s and state = any(%s) returning id",
                             got.state, got.error, row["id"], before)
        if moved and got.state == "failed" and lost and row["tenant"]:
            message = Outbound(row["recipient"], row["body"]["text"], about=row["about"])
            await put(c, row["tenant"], f"{row['id']}:lost", await lost(c, message, True))


async def send_one(channels: dict[str, Channel], lost: Lost | None = None, say: Say | None = None, sent: Sent | None = None) -> bool:
    """Send one message. What may have gone is never sent again. False if there is nothing to do.
    `say` puts it into their words; the English stays beside them in the row. `lost` hears of each that failed, or may have, and says whom to tell.
    `sent` hears of each that has gone. It may not wait, and what goes wrong in it changes nothing here."""
    async with db.tx() as c:
        stuck = await db.one(c, "select id, tenant, recipient, body, about, attempts from outbound where state = 'sending'"
                                " and changed_at < now() - %s order by id limit 1 for update skip locked", STUCK)
        if stuck:
            await c.execute("update outbound set changed_at = now() where id = %s", (stuck["id"],))
        row = stuck or await db.one(c, NEXT, list(channels))
    if not row:
        return False
    body = row["body"]
    message = Outbound(row["recipient"], body["text"], body["english"], tuple(Button(**b) for b in body["buttons"]), row["about"])
    said = {}
    if stuck:
        got = Receipt("unknown", error="stopped while sending")
    else:
        try:
            spoken = await say(row["tenant"], message, row["urgent"]) if say else message
            if spoken != message:
                said = {"said": {"text": spoken.text, "buttons": [{"id": b.id, "title": b.title} for b in spoken.buttons]}}
            got = await channels[message.to.split(":", 1)[0]].send(spoken, str(row["id"]))
        except Exception as e:
            log.exception("sending %s failed", row["id"])
            got = Receipt("unknown", error=type(e).__name__)
    state = got.state
    if state == "retry":
        state = "queued" if row["attempts"] < TRIES else "failed"
    wait = timedelta(seconds=5 * 4 ** (row["attempts"] - 1))
    async with db.tx(row["tenant"]) as c:
        await c.execute("update outbound set state = %s, external_id = %s, error = %s, changed_at = now(), next_try_at = now() + %s,"
                        " sent_at = case when %s then now() end, body = body || %s where id = %s",
                        (state, got.id, got.error, wait, state == "accepted", Jsonb(said), row["id"]))
        if lost and row["tenant"] and state in ("failed", "unknown"):
            await put(c, row["tenant"], f"{row['id']}:lost", await lost(c, message, state == "failed"))
    if sent and state == "accepted":
        try:
            sent(row["tenant"], spoken, row["source"])
        except Exception:
            log.exception("after sending %s", row["id"])
    return True
