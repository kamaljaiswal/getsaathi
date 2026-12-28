"""A vendor writes back. No agent and no tools: a small decision, dates read by code, and the vendor's own yes."""
from dataclasses import replace

from agentkit import drafts
from agentkit.identity import Caller
from agentkit.messages import Inbound, Outbound
from agentkit.sarvam.router import best
from agentkit.storage import db, outbox
from saathi.app import answers, numbers, words
from saathi.modules import assets, complaints, cover, vendors

THANKS = "Thank you."
NO_PHOTO = "I cannot pass on photos yet. Please tell it in words."
SAYS = {
    "day": "Names a day, a date or a time to come: tomorrow, Monday, Tuesday morning, kal 11 baje, Mangalwar, naale bartini, the 29th. Or says that they will come.",
    "refused": "Says that they cannot or will not do this repair at all, or do not repair such machines.",
    "later": "Says that they cannot come today or this week, or are busy now, and names no day on which they will come. They do not refuse the repair.",
    "repaired": "Says that the repair is finished: done, fixed, kaam ho gaya, kelsa aytu.",
    "thanks": "Only a greeting, thanks or okay, with no day or time in it.",
    "asks": "Asks only which machine it is, where it is, what is wrong with it, or who is writing.",
    "other": "Anything else: a price, another question, not sure yet, will tell later, needs a part or a photo."}
ACTIONS = {"day": "complaints.visit", "refused": "complaints.refuse", "repaired": "complaints.repaired", "price": "complaints.price"}      # price: read by code, below
HOUR = set("am pm baje bje gante ghante o clock oclock at subah shaam sham dopahar morning evening afternoon belagge sanje".split())
NEXT = set("next agle agla agli week hafte hafta munde mundina din day dina parso baad month mahine अगले हफ्ते ಮುಂದಿನ ವಾರ".split())     # another day, which we could not read
SURE = 0.5                       # they still have to say yes


LATER = set("tell inform confirm update know bataunga bataenge batata bolunga helthini tilisthini बताऊंगा ಹೇಳ್ತೀನಿ".split())     # "will tell tomorrow" is no promise to come


async def answer(router, m: Inbound, known: list[Caller]) -> list[Outbound]:
    if m.kind in ("photo", "document"):                  # its words are read like any others
        said = await answer(router, replace(m, kind="text"), known) if m.text.strip() else []
        return [*said, Outbound(m.sender, NO_PHOTO)]
    me = replace(await _place(m, known), turn=m.id, said="" if m.kind == "tap" else m.text)
    spoken, letters = words.language(me.said), words.in_own_letters(me.said)
    async with db.tx(me.tenant) as c:
        if spoken and (spoken, letters) != (me.language, me.own_letters):
            await vendors.remember_language(c, me.id, spoken, letters)
        await drafts.expire(c, me)
        draft = await drafts.current(c, me)
        out = [drafts.show(draft, me.address)] if draft and draft.turn == m.id else await answers.settle(c, me, m, draft)
        if out is None and draft and _yes_and_more(draft, m.text) and await outbox.had_seen(c, me.address, draft.about, m.id):
            at = complaints.find_time(m.text)
            if at and await drafts.fill(c, me, draft.action, {"at": at.isoformat()}, lambda was: was.get("complaint") == draft.data.get("complaint")):
                out = await drafts.yes(c, me, await drafts.current(c, me))
            else:
                out = await drafts.yes(c, me, draft) + (await complaints.pass_on(c, me, m.text))[1:]
        if out is not None:
            await outbox.put(c, me.tenant, m.id, out)
            return []
    says, score = best((await router.decide(numbers.without(m.text), {"says": SAYS}))["says"]) if m.text.strip() else ("other", 1.0)
    unclear = score < SURE
    async with db.tx(me.tenant) as c:
        await outbox.put(c, me.tenant, m.id, await _reply(c, me, m, draft, "other" if unclear else says, unclear))
    return []


async def _reply(c, me: Caller, m: Inbound, draft, says: str, unclear: bool) -> list[Outbound]:
    waiting = await complaints.waiting(c, me.id)
    asked = (await outbox.last_about(c, me.address)).get("renewal")
    if asked and not draft and (says not in ACTIONS or not waiting) and (says != "thanks" or await outbox.asked(c, me.address)):
        subject = await cover.about(c, asked)            # we asked for a price: whatever they say goes to the managers
        if subject:
            return await complaints.pass_on(c, me, m.text, subject)
    if says == "thanks" or any(answers.plain(m)):
        says = "day" if not draft and any(x.status == "told" for x in waiting) and await outbox.asked(c, me.address) else "thanks"
    day, note = complaints.find_day(m.text, await db.today(c)), []
    if day and says in ("thanks", "other") and not drafts.asking(m.text) and not LATER & set(drafts.split(m.text)):
        # "naale bartini, visit is 300": the day is asked, and the rest is passed on
        note = (await complaints.pass_on(c, me, m.text))[1:] if says == "other" and not unclear else []
        says = "day"
    other_time = says == "later" and waiting
    if other_time:                                          # not then, but they do not refuse: the managers read it, and we ask for a day
        note, says, day = (await complaints.pass_on(c, me, m.text))[1:], "day", None
    named = {a.id for a in assets.find(m.text, await assets.everything(c))}
    at = None if other_time else complaints.find_time(m.text)
    if at and not day and says in ("day", "thanks", "other") and not (LATER | NEXT) & set(words.split(m.text)):       # only an hour: for the day we know
        if draft and draft.action == ACTIONS["day"]:
            await drafts.fill(c, me, draft.action, {"at": at.isoformat()}, lambda was: was.get("complaint") == draft.data.get("complaint"))
            return [drafts.show(await drafts.current(c, me), me.address)]
        booked = {x.visit_day for x in waiting if x.status == "visit" and x.visit_day >= await db.today(c)}
        says, day = "day", booked.pop() if len(booked) == 1 else None
    cost = complaints.price(m.text) if says == "other" and (not draft or draft.action == ACTIONS["price"]) else None
    if cost and waiting:                                 # an amount: a manager can agree to it. All else is passed on in their words
        says = "price"
    if says in ACTIONS and waiting and (not named or named & {x.asset for x in waiting}):
        await drafts.start(c, me, ACTIONS[says], {"said": m.text} | ({"day": day.isoformat()} if says == "day" and day else {})
                           | ({"at": at.isoformat()} if says == "day" and at else {}) | ({"cost": cost} if says == "price" else {}))
        if draft:                                        # "no, Wednesday": the new answer takes the place of the old
            await drafts.replace_with_new(c, me, draft)
        now = await drafts.current(c, me)
        return note + [drafts.show(now, me.address) if now else Outbound(me.address, THANKS)]
    if says == "asks" and (known := await complaints.facts(c, me)):
        return known + ([drafts.show(draft, me.address)] if draft else [])
    if says == "thanks":
        return [drafts.show(draft, me.address)] if draft else [Outbound(me.address, THANKS)]
    return await complaints.pass_on(c, me, m.text) + ([drafts.show(draft, me.address)] if draft else [])


def _yes_and_more(draft: drafts.Draft, text: str) -> bool:
    """"Yes, 11 am" to "you come on Tuesday. Is that right?": a yes, and an hour to pass on."""
    first, *rest = words.split(text) or [""]
    return (draft.action == ACTIONS["day"] and not draft.asks and words.is_yes(first) and bool(rest)
            and all(w.isdecimal() or w in HOUR for w in rest))


async def _place(m: Inbound, known: list[Caller]) -> Caller:
    """A vendor may work for several places: whose button it is, whose machine they name, or who wrote to them last."""
    if len(known) == 1:
        return known[0]
    button = m.text.partition(":")[2].partition(".")[0] if m.kind == "tap" else ""
    named = []
    for k in known:
        async with db.tx(k.tenant) as c:
            if button and await drafts.owns(c, k, button):
                return k
            if not button:
                found = {a.id for a in assets.find(m.text, await assets.everything(c))}
                named += [k] if found & {x.asset for x in await complaints.waiting(c, k.id)} else []
    if len(named) == 1:
        return named[0]
    async with db.tx() as c:
        last = await outbox.last_place(c, m.sender, m.id)
    return next((k for k in known if k.tenant == last), known[0])
