"""A vendor writes back. No agent and no tools: a small decision, dates read by code, and the vendor's own yes."""
from dataclasses import replace

from agentkit import drafts
from agentkit.identity import Caller
from agentkit.messages import Inbound, Outbound
from agentkit.sarvam.router import best
from agentkit.storage import db, outbox
from saathi.app import answers
from saathi.modules import complaints

THANKS = "Thank you."
SAYS = {
    "day": "Names a day, a date or a time to come: tomorrow, Monday, kal 11 baje, Mangalwar, naale, the 29th. Or says that they will come.",
    "refused": "Says that they cannot or will not do this repair at all, or do not repair such machines.",
    "repaired": "Says that the repair is finished: done, fixed, kaam ho gaya, kelsa aytu.",
    "thanks": "Only a greeting, thanks or okay, with no day or time in it.",
    "other": "Anything else: a price, a question, not sure yet, will tell later, needs a part or a photo."}
ACTIONS = {"day": "complaints.visit", "refused": "complaints.refuse", "repaired": "complaints.repaired"}
SURE = 0.5                       # they still have to say yes


async def answer(router, m: Inbound, known: list[Caller]) -> list[Outbound]:
    me = replace(await _place(m.sender, known), turn=m.id, said="" if m.kind == "tap" else m.text)
    async with db.tx(me.tenant) as c:
        await drafts.expire(c, me)
        draft = await drafts.current(c, me)
        out = [drafts.show(draft, me.address)] if draft and draft.turn == m.id else await answers.settle(c, me, m, draft)
        if out is not None:
            await outbox.put(c, me.tenant, m.id, out)
            return []
    says, score = best((await router.decide(m.text, {"says": SAYS}))["says"]) if m.text.strip() else ("other", 1.0)
    if score < SURE:
        says = "other"
    async with db.tx(me.tenant) as c:
        waiting = await complaints.waiting(c, me.id)
        if says == "thanks" or any(answers.plain(m)):
            says = "day" if any(x.status == "told" for x in waiting) and not draft else "thanks"
        day = complaints.find_day(m.text, await db.today(c))
        note = []
        if day and says in ("thanks", "other"):          # "naale bartini, visit is 300": the day is asked, the rest is passed on
            note = (await complaints.pass_on(c, me, m.text))[1:] if says == "other" and len(m.text.split()) > 4 else []
            says = "day"
        if says in ACTIONS and waiting:
            data = {"said": m.text}
            if says == "day":
                data |= {"day": day.isoformat()} if day else {}
            await drafts.start(c, me, ACTIONS[says], data)
            if draft:                                    # "no, Wednesday": the new answer takes the place of the old
                await drafts.replace_with_new(c, me, draft)
            now = await drafts.current(c, me)
            out = note + [drafts.show(now, me.address) if now else Outbound(me.address, THANKS)]
        elif says == "thanks":
            out = [drafts.show(draft, me.address)] if draft else [Outbound(me.address, THANKS)]
        else:
            out = await complaints.pass_on(c, me, m.text)
            out += [drafts.show(draft, me.address)] if draft else []
        await outbox.put(c, me.tenant, m.id, out)
    return []


async def _place(address: str, known: list[Caller]) -> Caller:
    """A vendor may work for several places: the one that wrote to them last. Its name is in the question they agree to."""
    if len(known) == 1:
        return known[0]
    async with db.tx() as c:
        last = await db.one(c, "select tenant from outbound where recipient = %s and tenant is not null order by id desc limit 1", address)
    return next((k for k in known if last and k.tenant == last["tenant"]), known[0])
