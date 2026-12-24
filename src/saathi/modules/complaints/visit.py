"""What a vendor can answer: a day, that they cannot do it, or that it is repaired. Each needs their own yes, like everybody's."""
from datetime import date

from agentkit import drafts
from agentkit.identity import Caller
from agentkit.messages import Outbound
from agentkit.module import Ask, Gone, Ready
from agentkit.storage import db
from saathi.modules import assets, people
from saathi.modules.complaints import days, queries, rules

NONE = "Thank you. There is no repair waiting for you now."
WHEN = "Which day can you come?"


class _VendorAnswer:
    """Data: said, their words; complaint, once we know which."""
    roles = ("vendor",)

    async def prepare(self, c, me: Caller, data: dict) -> Ask | Ready | Gone:
        waiting = await queries.waiting(c, me.id)
        chosen = [x for x in waiting if x.id == data.get("complaint")]
        if "complaint" in data and not chosen:
            return Gone(NONE)
        everything = {a.id: a for a in await assets.everything(c)}
        if not chosen:
            named = {a.id for a in assets.find(data["said"], list(everything.values()))}
            chosen = [x for x in waiting if x.asset in named] or waiting
        if not chosen:
            return Gone(NONE)
        if len({x.asset for x in chosen}) > 1:
            return Ask("complaint", assets.which([a for a in everything.values() if a.id in {x.asset for x in chosen}]))
        x = chosen[-1]
        return await self.ready(c, x, f"{everything[x.asset].name} at {await queries.place(c)}", {**data, "complaint": x.id})

    async def read(self, c, me: Caller, data: dict, field: str, text: str) -> dict | None:
        if field == "day":
            day = days.find(text, await db.today(c))
            return {**data, "day": day.isoformat()} if day else None
        waiting = await queries.waiting(c, me.id)
        ids = {x.asset for x in waiting}
        one = assets.pick(text, [a for a in await assets.everything(c) if a.id in ids])
        return {**data, "complaint": [x.id for x in waiting if x.asset == one.id][-1]} if one else None

    async def apply(self, c, me: Caller, data: dict) -> list[Outbound]:
        x = await queries.get(c, data["complaint"])
        name = (await assets.get(c, x.asset)).name
        return await self.done(c, me, x, name, data, {"complaint": x.id})


class Visit(_VendorAnswer):
    name = "complaints.visit"

    async def ready(self, c, x: queries.Complaint, what: str, data: dict) -> Ask | Ready:
        today = await db.today(c)
        day = date.fromisoformat(data["day"]) if data.get("day") else None
        if not day:
            return Ask("day", f"{WHEN} It is for {what}.")
        if not 0 <= (day - today).days <= days.FAR:
            return Ask("day", f"I cannot note {days.say(day)}. {WHEN} It is for {what}.")
        return Ready(f"{what}: you come on {days.say(day)}. Is that right?", data)

    async def done(self, c, me, x, name, data, about) -> list[Outbound]:
        day = date.fromisoformat(data["day"])
        changed = "now " if x.status == "visit" and x.visit_day != day else ""
        await queries.move(c, x, "visit", visit_day=day)
        line = f"{me.name} will {changed}come for {name} on {days.say(day)}."
        return [Outbound(me.address, "Thank you. I have told them.", about=about),
                *(Outbound(to, line, about=about) for to in await everybody(c, x))]


class Refuse(_VendorAnswer):
    name = "complaints.refuse"

    async def ready(self, c, x, what, data) -> Ready:
        return Ready(f"{what}: you cannot do this repair. Shall I tell them so?", data)

    async def done(self, c, me, x, name, data, about) -> list[Outbound]:
        await queries.move(c, x, "refused")
        line = f"{me.name} cannot repair {name}. They wrote: \"{data['said'][:300]}\". Please call them, or somebody else."
        return [Outbound(me.address, "Okay. I have told them.", about=about), *(Outbound(to, line, about=about) for to in await everybody(c, x))]


class Repaired(_VendorAnswer):
    """The people of the place decide whether it works. So a vendor's word only asks them."""
    name = "complaints.repaired"

    async def ready(self, c, x, what, data) -> Ready:
        return Ready(f"{what} is repaired. Is that right?", data)

    async def done(self, c, me, x, name, data, about) -> list[Outbound]:
        who = await people.get(c, x.raised_by)
        asked = await drafts.ask(c, me, who, "complaints.close" if who.role == "manager" else "complaints.fix", {"complaint": x.id, "vendor_says": me.name})
        return [Outbound(me.address, "Thank you. I am asking them to check it.", about=about), *asked]


async def everybody(c, x: queries.Complaint) -> list[str]:
    """Those who should hear about it, each once."""
    raised = [(await people.get(c, id)).address for id in (x.raised_by, *x.also)]
    return list(dict.fromkeys(a for a in [*raised, *(m.address for m in await people.managers(c))] if a))


async def pass_on(c, me: Caller, text: str) -> list[Outbound]:
    """Something else, such as a price or a question: the managers read it in the vendor's own words."""
    waiting = await queries.waiting(c, me.id)
    about = {"complaint": waiting[-1].id} if len({x.id for x in waiting}) == 1 else {}
    what = f" about {(await assets.get(c, waiting[0].asset)).name}" if about else ""
    return [Outbound(me.address, "Thank you. I have passed it on.", about=about),
            *(Outbound(m.address, f"{me.name} wrote{what}: \"{rules.tidy(text)}\"", about=about) for m in await people.managers(c))]
