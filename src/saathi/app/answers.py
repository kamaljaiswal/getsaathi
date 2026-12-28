"""An answer to the open question, from anybody: a button, a plain yes or no, or words that fit."""
from agentkit import drafts
from agentkit.identity import Caller
from agentkit.messages import Inbound, Outbound
from agentkit.storage import outbox
from saathi.app import names, words

CHOICES = {"asset", "complaint", "vendor", "firm", "kind", "how"}       # one of a few, which we keep in English: an answer in another language is translated
WORKS = "works"                  # "is it working now?": the same. Nothing is closed by it, a manager is asked first
STALE = "That question is already closed."
STALE_NEXT = "That one is answered already. This one is still open:"


def plain(m: Inbound) -> tuple[bool, bool]:
    if m.kind == "tap":
        verb = m.text.partition(":")[0]
        return verb == "yes", verb == "no"
    return words.is_yes(m.text), words.is_no(m.text)


async def settle(c, me: Caller, m: Inbound, draft: drafts.Draft | None) -> list[Outbound] | None:
    """What to send, or None if this is about something else. Everything it saves is in the caller's transaction."""
    yes, no = plain(m)
    if m.kind == "tap":
        which, _, version = m.text.partition(":")[2].partition(".")
        if not draft or which != str(draft.id) or not (yes or no):
            return [Outbound(me.address, STALE_NEXT), drafts.show(draft, me.address)] if draft else [Outbound(me.address, STALE)]
        if version != str(draft.version) or (yes and draft.asks and not draft.asks.no_is_answer):
            return [drafts.show(draft, me.address)]                  # the question has changed since that button
    if not draft:
        return None
    asks, decides = draft.asks, bool(draft.asks and draft.asks.no_is_answer)
    if m.kind != "tap" and (yes or no or decides) and not await outbox.had_seen(c, me.address, draft.about, m.id):
        return [drafts.show(draft, me.address)] if yes or no else None      # their words were for an older question
    if m.kind != "tap" and hasattr(drafts.ACTIONS[draft.action], "declined") and words.later(m.text):
        await drafts.fill(c, me, draft.action, {"later": True}, lambda was: was.get("contract") == draft.data.get("contract"))
        return await drafts.drop(c, me, await drafts.current(c, me))
    if m.kind != "tap" and words.stops(m.text):
        return await drafts.drop(c, me, draft)
    if asks and yes and not decides and m.kind != "tap":
        return [drafts.show(draft, me.address)]                      # a bare yes names no fault, place or date: ask again
    if asks and (decides or not no):
        out = await drafts.answer(c, me, draft, "yes" if yes and decides else "no" if no and decides else m.text)
        if out is None and asks.field in CHOICES | {WORKS} and m.kind != "tap":
            english = await names.in_english(m.text, words.language(m.text, me.language))
            if english != m.text:
                out = await drafts.answer(c, me, draft, english)
        return out
    if no:
        return await drafts.drop(c, me, draft)
    if not yes and hasattr(drafts.ACTIONS[draft.action], "meant") and (other := await drafts.ACTIONS[draft.action].meant(c, draft.data, m.text)):
        await drafts.fill(c, me, draft.action, other, lambda was: was == draft.data)
        return [drafts.show(await drafts.current(c, me), me.address)]
    return await drafts.yes(c, me, draft) if yes else None
