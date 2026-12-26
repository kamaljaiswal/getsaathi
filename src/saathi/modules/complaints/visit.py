"""What a vendor can answer: a day, that they cannot do it, or that it is repaired. Each needs their own yes, like everybody's."""
from datetime import date, datetime, time

from agentkit import drafts
from agentkit.identity import Caller
from agentkit.messages import Outbound
from agentkit.module import Ask, Gone, Ready
from agentkit.storage import db
from saathi.modules import assets, people
from saathi.modules.complaints import days, queries, rules

NONE = "Thank you. There is no repair waiting for you now."
WHEN = "Which day can you come?"
WHEN_NOW = "Which day and time can you come?"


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
        both = [y.problem for y in waiting if y.asset == x.asset]          # one visit is for all that is wrong with it
        what = f"{everything[x.asset].name} ({', '.join(both)})" if len(both) > 1 else everything[x.asset].name
        return await self.ready(c, x, f"{what} at {await queries.place(c)}", {**data, "complaint": x.id})

    async def read(self, c, me: Caller, data: dict, field: str, text: str) -> dict | None:
        if field == "day":
            day = days.find(text, await db.today(c))
            at = days.find_time(text)
            if _passed(data, await db.now(c)):               # "tomorrow" does not mean the hour that was too late today
                data = {k: v for k, v in data.items() if k != "at"}
            return {**data, "day": day.isoformat()} | ({"at": at.isoformat()} if at else {}) if day else None
        waiting = await queries.waiting(c, me.id)
        ids = {x.asset for x in waiting}
        one = assets.pick(text, [a for a in await assets.everything(c) if a.id in ids])
        return {**data, "complaint": [x.id for x in waiting if x.asset == one.id][-1]} if one else None

    async def apply(self, c, me: Caller, data: dict) -> list[Outbound]:
        x = await queries.get(c, data["complaint"])
        same = [await queries.get(c, y.id) for y in await queries.waiting(c, me.id) if y.asset == x.asset]
        return await self.done(c, me, same, (await assets.get(c, x.asset)).name, data, {"complaint": x.id})


def _hour(data: dict) -> time | None:
    return time.fromisoformat(data["at"]) if data.get("at") else None


def _passed(data: dict, now: datetime) -> bool:
    """Is it an hour that is over? Without an hour, today is still a good day."""
    return bool(data.get("day") and data.get("at")) and datetime.combine(date.fromisoformat(data["day"]), _hour(data)) <= now


class Visit(_VendorAnswer):
    name = "complaints.visit"

    async def ready(self, c, x: queries.Complaint, what: str, data: dict) -> Ask | Ready:
        today = await db.today(c)
        day = date.fromisoformat(data["day"]) if data.get("day") else None
        if not day:
            return Ask("day", f"{WHEN} It is for {what}.")
        if not 0 <= (day - today).days <= days.FAR:
            return Ask("day", f"I cannot note {days.say(day)}. {WHEN} It is for {what}.")
        if _passed(data, await db.now(c)):               # also when it passed before they said yes
            return Ask("day", f"{days.say(day, _hour(data))} has already passed. {WHEN_NOW} It is for {what}.")
        return Ready(f"{', '.join(what.rsplit(' at ', 1))}. You will come on {days.say(day, _hour(data))}. Is that right?", data)

    async def done(self, c, me, all_, name, data, about) -> list[Outbound]:
        day, at = date.fromisoformat(data["day"]), _hour(data)
        changed = "now " if any(x.status == "visit" and (x.visit_day, x.visit_time) != (day, at) for x in all_) else ""
        for x in all_:
            await queries.move(c, x, "visit", visit_day=day, visit_time=at)
        line = f"{me.name} will {changed}come for {name} on {days.say(day, at)}."
        return [Outbound(me.address, "Thank you. I have told them.", about=about),
                *(Outbound(p.address, line, about=about) for p in await everybody(c, all_))]


class Refuse(_VendorAnswer):
    name = "complaints.refuse"

    async def ready(self, c, x, what, data) -> Ready:
        return Ready(f"{what}: you cannot do this repair. Shall I tell them so?", data)

    async def done(self, c, me, all_, name, data, about) -> list[Outbound]:
        for x in all_:
            await queries.move(c, x, "refused")
        line = f"{me.name} cannot repair {name}."            # their own words may name a price, which is for managers only
        more = f" They wrote: \"{data['said'][:300]}\". Please call them, or somebody else."
        return [Outbound(me.address, "Okay. I have told them.", about=about),
                *(Outbound(p.address, line + (more if p.role == "manager" else ""), about=about) for p in await everybody(c, all_))]


class Repaired(_VendorAnswer):
    """The people of the place decide whether it works. So a vendor's word only asks them."""
    name = "complaints.repaired"

    async def ready(self, c, x, what, data) -> Ready:
        return Ready(f"{what} is repaired. Is that right?", data)

    async def done(self, c, me, all_, name, data, about) -> list[Outbound]:
        here, asked = {p.id: p for p in await people.everyone(c) if p.address}, []
        for x in all_:                                       # whoever reported it, or the managers if they have left
            for who in [here[x.raised_by]] if x.raised_by in here else await people.managers(c):
                asked += await drafts.ask(c, me, who, "complaints.close" if who.role == "manager" else "complaints.fix",
                                          {"complaint": x.id, "vendor_says": me.name, "as": queries.stamp(x)})
        return [Outbound(me.address, "Thank you. I am asking them to check it.", about=about), *asked]


async def facts(c, me: Caller) -> list[Outbound]:
    """They ask which one, where it is or what is wrong: we know that, so nobody has to be asked."""
    waiting, place = await queries.waiting(c, me.id), await queries.place(c)
    plates, lines = await assets.all_bought(c), []
    for x in waiting:
        a, model = await assets.get(c, x.asset), plates[x.asset]["model"]
        lines.append(f"{a.name}: {x.problem}. It is at {place}{f', {a.place}' if a.place else ''}.{f' Model: {model}.' if model else ''}")
    if not lines:
        return []
    ask = f" {WHEN}" if any(x.status == "told" for x in waiting) else ""
    return [Outbound(me.address, "\n".join(lines) + ask, about={"complaint": waiting[-1].id})]


async def everybody(c, all_: list[queries.Complaint]) -> list[Caller]:
    """Those who should hear about it and are still here."""
    raised = {id for x in all_ for id in (x.raised_by, *x.also)}
    return [p for p in await people.everyone(c) if p.address and (p.role == "manager" or p.id in raised)]


async def pass_on(c, me: Caller, text: str, subject: str = "") -> list[Outbound]:
    """Something else, such as a price or a question: the managers read it in the vendor's own words."""
    waiting = await queries.waiting(c, me.id)
    about = {"complaint": waiting[-1].id} if len({x.id for x in waiting}) == 1 else {}
    if subject:
        about = {}
    what = f" about {subject or (await assets.get(c, waiting[0].asset)).name}" if subject or about else ""
    return [Outbound(me.address, "Thank you. I have passed it on.", about=about),
            *(Outbound(m.address, f"{me.name} wrote{what}: \"{' '.join(text.split())[:1000]}\"", about=about) for m in await people.managers(c))]
