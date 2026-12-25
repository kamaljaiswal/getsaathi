"""Changes that wait for a person's yes. Nothing is saved before it, and one yes saves once."""
import json
import re
from dataclasses import asdict, dataclass, replace
from typing import Callable

from psycopg.types.json import Jsonb

from agentkit.identity import Caller
from agentkit.messages import Button, Outbound
from agentkit.module import Action, Ask, Gone, Ready
from agentkit.storage import db

ACTIONS: dict[str, Action] = {}


@dataclass(frozen=True)
class Draft:
    id: int
    action: str
    data: dict
    asks: Ask | None             # the open question; None: waiting for a yes
    summary: str | None
    turn: str                    # the message that began it
    version: int = 0             # of its question: a yes is for the one they saw
    gone: bool = False           # nothing left to agree to; the summary says why
    agreed: bool = False         # the last answer was the yes

    @property
    def about(self) -> dict:
        return {"draft": self.id, "version": self.version}


def register(modules) -> None:
    ACTIONS.clear()
    for action in (a for m in modules for a in m.actions):
        if action.name in ACTIONS:
            raise RuntimeError(f"two actions are named {action.name}")
        ACTIONS[action.name] = action


async def start(c, whom: Caller, action: str, data: dict, nth: int = 0) -> str | None:
    """Gives the reason if there is nothing to agree to. Open it, or let it wait if this person has another one open. `nth`: tells two equal ones of one message apart."""
    await _lock(c, whom)
    data = {**data, "turn": whom.turn}
    row = await db.one(c, "insert into draft (tenant, who, action, data, key, state) values (%s, %s, %s, %s, %s, 'queued')"
                          " on conflict (tenant, who, key) do nothing returning *",
                       whom.tenant, whom.who, ACTIONS[action].name, Jsonb(data), json.dumps([action, data, nth], sort_keys=True))
    if row and not await current(c, whom):
        return now.summary if (now := await _prepare(c, whom, _draft(row))).gone else None


async def ask(c, me: Caller, whom: Caller, action: str, data: dict) -> list[Outbound]:
    """What I said needs an answer from another person: start one for them and give its question. Nothing to send if another of theirs is open: it comes after that."""
    whom = replace(whom, turn=me.turn)
    shown = await expire(c, whom)                        # an old one must not stand in the way
    before = await current(c, whom)
    await start(c, whom, action, data)
    now = await current(c, whom)
    return shown or ([show(now, whom.address)] if now and not before else [])


async def fill(c, me: Caller, action: str, data: dict, same: Callable[[dict], bool]) -> bool:
    """They told more about one that is open or waits: put it into that one. False: `same`, given its data, fits none."""
    await _lock(c, me)
    rows = await db.rows(c, "select * from draft where who = %s and action = %s and state in ('open', 'queued') order by state, id", me.who, action)
    row = next((r for r in rows if same(r["data"])), None)
    if row:
        d = _draft({**row, "data": {**row["data"], **{k: v for k, v in data.items() if v not in ("", None)}, "turn": me.turn}})
        await (_prepare(c, me, d) if row["state"] == "open" else c.execute("update draft set data = %s where id = %s", (Jsonb(d.data), d.id)))
    return bool(row)


async def more(c, me: Caller) -> bool:
    """Is another of theirs waiting behind the one that is open?"""
    return bool(await db.one(c, "select 1 as yes from draft where who = %s and state = 'queued' limit 1", me.who))


async def owns(c, me: Caller, id: str) -> bool:
    """Was this one ever put to them?"""
    return id.isdecimal() and await db.one(c, "select 1 as yes from draft where id = %s and who = %s", int(id), me.who) is not None


async def replace_with_new(c, me: Caller, wrong: Draft) -> bool:
    """They corrected the open one: drop it, and open the one this same message began. False: it began none."""
    await _lock(c, me)
    row = await db.one(c, "select * from draft where who = %s and state = 'queued' and data ->> 'turn' = %s order by id limit 1",
                       me.who, me.turn)
    if not row or not await _still_open(c, me, wrong):
        return False
    await _close(c, wrong, "dropped")
    new = _draft(row)
    await _prepare(c, me, replace(new, data={**new.data, "instead_of": {k: v for k, v in wrong.data.items() if k != "instead_of"}}))
    return True


async def waits(c, me: Caller) -> bool:
    """Did this message begin one that waits behind the open one?"""
    return bool(await db.one(c, "select 1 as yes from draft where who = %s and state = 'queued' and data ->> 'turn' = %s limit 1",
                             me.who, me.turn))


async def current(c, whom: Caller) -> Draft | None:
    row = await db.one(c, "select * from draft where who = %s and state = 'open'", whom.who)
    return _draft(row) if row else None


def show(draft: Draft, to: str) -> Outbound:
    if draft.gone:
        return Outbound(to, draft.summary)
    if draft.asks:
        return Outbound(to, draft.asks.question, about=draft.about)
    buttons = Button(f"yes:{draft.id}.{draft.version}", "Yes"), Button(f"no:{draft.id}.{draft.version}", "No")
    return Outbound(to, draft.summary, buttons=buttons, about=draft.about)


async def answer(c, me: Caller, draft: Draft, text: str) -> list[Outbound] | None:
    """Try their words as the answer to the open question. None: they were about something else."""
    await _lock(c, me)
    now = await _still_open(c, me, draft)
    if not now or not now.asks:
        return None
    data = await ACTIONS[now.action].read(c, me, dict(now.data), now.asks.field, text)
    if data is None:
        return None
    fresh = await _prepare(c, me, replace(now, data={**data, "turn": now.turn}))
    if fresh.agreed and me.role in ACTIONS[now.action].roles:
        return await _apply(c, me, fresh)
    return [show(fresh, me.address), *(await _next(c, me) if fresh.gone else [])]


async def yes(c, me: Caller, draft: Draft) -> list[Outbound]:
    """Save it, unless things changed since they read the summary: then show the new one. The caller puts these in the outbox."""
    await _lock(c, me)
    now = await _still_open(c, me, draft)
    if not now:
        return await _already(c, me, draft)
    action = ACTIONS[now.action]
    if me.role not in action.roles:
        return [Outbound(me.address, f"Only a {' or a '.join(action.roles)} can say yes to this.")]
    fresh = await _prepare(c, me, now)
    if fresh.gone:
        return [show(fresh, me.address), *await _next(c, me)]
    if fresh.asks or fresh.version != draft.version:
        return [show(fresh, me.address)]
    return await _apply(c, me, fresh)


async def _apply(c, me: Caller, draft: Draft) -> list[Outbound]:
    told = await ACTIONS[draft.action].apply(c, me, draft.data)
    await _close(c, draft, "saved")
    await db.log(c, me, draft.action, draft=draft.id)
    return [*told, *await _next(c, me)]


async def drop(c, me: Caller, draft: Draft) -> list[Outbound]:
    await _lock(c, me)
    now = await _still_open(c, me, draft)
    if not now:
        return await _already(c, me, draft)
    await _close(c, now, "dropped")
    action = ACTIONS[now.action]
    told = await action.refused(c, me, now.data) if hasattr(action, "refused") else []      # it may tell whoever asked for it
    return [Outbound(me.address, action.declined(now.data) if hasattr(action, "declined") else "Okay, I have not done anything."), *told, *await _next(c, me)]


async def expire(c, me: Caller) -> list[Outbound]:
    """Drop what is older than a day. A younger one that waited behind it opens."""
    await _lock(c, me)
    await c.execute("update draft set state = 'dropped' where who = %s and state in ('open', 'queued')"
                    " and created_at < now() - interval '1 day'", (me.who,))
    return [] if await current(c, me) else await _next(c, me)


async def _lock(c, me: Caller) -> None:
    """One change at a time in a place, so that two people cannot both report the same thing at the same moment."""
    await c.execute("select pg_advisory_xact_lock(hashtext('draft'), %s)", (me.tenant,))


async def _still_open(c, me: Caller, draft: Draft) -> Draft | None:
    row = await db.one(c, "select * from draft where id = %s and who = %s and state = 'open' for update", draft.id, me.who)
    return _draft(row) if row else None


async def _already(c, me: Caller, draft: Draft) -> list[Outbound]:
    """A second tap on the same button, or a tap on an old one."""
    row = await db.one(c, "select state from draft where id = %s and who = %s", draft.id, me.who)
    saved = row and row["state"] == "saved"
    return [Outbound(me.address, "That is already done." if saved else "That one is closed. I have not done anything.")]


async def _next(c, me: Caller) -> list[Outbound]:
    """Open the one that has waited longest, if any, and show it. One that is needed no more says so."""
    gone = []
    while row := await db.one(c, "select * from draft where who = %s and state = 'queued' order by id limit 1", me.who):
        draft = await _prepare(c, me, _draft(row))
        if not draft.gone:
            return [*gone, show(draft, me.address)]
        gone.append(show(draft, me.address))
    return gone


async def _prepare(c, whom: Caller, draft: Draft) -> Draft:
    """Ask the action what is missing, and keep its question or its summary."""
    got = await ACTIONS[draft.action].prepare(c, whom, dict(draft.data))
    if isinstance(got, Gone):
        await _close(c, draft, "dropped")
        return replace(draft, asks=None, summary=got.text, gone=True)
    ready = isinstance(got, Ready)
    data = {**got.data, "turn": draft.turn} if ready else draft.data
    row = await db.one(c, "update draft set state = 'open', data = %s, asks = new.asks, summary = new.summary, version = version"
                          " + case when (draft.asks, draft.summary) is distinct from (new.asks, new.summary) then 1 else 0 end"
                          " from (select %s::jsonb as asks, %s::text as summary) new where id = %s returning draft.*",
                       Jsonb(data), None if ready else Jsonb(asdict(got)), got.summary if ready else None, draft.id)
    return replace(_draft(row), agreed=ready and got.agreed)


async def _close(c, draft: Draft, state: str) -> None:
    await c.execute("update draft set state = %s where id = %s", (state, draft.id))


def _draft(row: dict) -> Draft:
    asks = Ask(**row["asks"]) if row["asks"] else None
    return Draft(row["id"], row["action"], row["data"], asks, row["summary"], row["data"].get("turn", ""), row["version"])


# Reading an answer: for the `read` of an action, and the rules it uses.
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
