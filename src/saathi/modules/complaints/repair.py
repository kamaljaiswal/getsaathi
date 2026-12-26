"""It is working again: staff say so, a manager closes it."""
import re

from agentkit import drafts
from agentkit.drafts import asking
from agentkit.identity import Caller
from agentkit.messages import Outbound
from agentkit.module import Ask, Gone, Ready
from saathi.modules import assets, cover, people, vendors
from saathi.modules.complaints import money, queries, rules, state
from saathi.modules.complaints.actions import to_vendor

NO_PRICE = ("Nothing", "I don't know")
CLOSED = "That one is already closed."
OWN = re.compile(r"\b(our\s?selves|our\s?self|my\s?self|khud|apne aap|naave|naane|naavu)\b|खुद|स्वयं|ನಾವೇ|ನಾನೇ", re.IGNORECASE)      # they mended it, not the vendor
CHANGED = "That has changed since I asked, so there is nothing to answer."


class _Repair:
    """Data: words, said; complaint, once we know which. vendor_says, staff_says: who told us, if we ask."""

    async def fits(self, c, me: Caller, data: dict) -> list[queries.Complaint]:
        return await candidates(c, me, data)

    async def prepare(self, c, me: Caller, data: dict) -> Ask | Ready | Gone:
        found = await self.fits(c, me, data)
        if not found:
            return Gone(CLOSED)
        everything = {a.id: a for a in await assets.everything(c)}
        if len({x.asset for x in found}) > 1:
            return Ask("complaint", assets.which([a for a in everything.values() if a.id in {x.asset for x in found}]))
        x = found[0]
        if data.get("as", queries.stamp(x)) != queries.stamp(x):
            return Gone(CHANGED)
        vendor = await vendors.get(c, x.vendor) if x.vendor else None
        return await self.ready(c, me, x, await _name(c, x), vendor, {**data, "complaint": x.id})

    async def read(self, c, me: Caller, data: dict, field: str, text: str) -> dict | None:
        if field == "complaint":
            found = await self.fits(c, me, data)
            ids = {x.asset for x in found}
            one = assets.pick(text, [a for a in await assets.everything(c) if a.id in ids])
            return {**data, "complaint": next(x.id for x in found if x.asset == one.id)} if one else None
        everything = await assets.everything(c)
        there = await self.fits(c, me, data)
        if not there:
            return data                                      # closed meanwhile: `prepare` says so
        x, data = there[0], {**data, "complaint": there[0].id}      # a question keeps nothing but what they told us
        about = next(a for a in everything if a.id == x.asset)
        if asking(text) or assets.names_another(text, about, everything):
            return None
        if field == "quote" and text in ("yes", "no"):       # "no" to the agreed price: then how much?
            return {**data, "amount": str(x.quote), "asked": True} if text == "yes" else {**data, "charged": True}
        return self.answer(data, field, text)

    async def lapsed(self, c, me: Caller, data: dict) -> list[Outbound]:
        """Somebody said that it works and nobody confirmed it: the managers hear that it is still open."""
        who = data.get("vendor_says") or data.get("staff_says")
        if not who or "complaint" not in data:
            return []
        x = await queries.get(c, data["complaint"])
        line = f"{who} said that {await _name(c, x)} is working again, but nobody has confirmed it, so it is not closed. Please check it and tell me."
        return [Outbound(m.address, line, about={"complaint": x.id}) for m in await people.managers(c)]

    async def waiting(self, c, me: Caller, data: dict) -> str:
        x = await queries.get(c, data["complaint"])
        who = data.get("vendor_says") or data.get("staff_says")
        return f"{who} says that {await _name(c, x)} is working again. I will ask you about it after you answer this:"

    async def tell_again(self, c, me: Caller, x, name: str, data: dict) -> list[Outbound]:
        """It was not repaired after all."""
        about, others = {"complaint": x.id}, [m for m in await people.managers(c) if m.id != me.id]
        vendor = await vendors.get(c, x.vendor) if data["tell"] else None
        await queries.move(c, x, "told" if vendor else "open") if rules.may_move(x.status, "told" if vendor else "open") else None
        result = f"I have told {vendor.name} again." if vendor else "It stays open."
        out = [Outbound(me.address, f"Okay. {result}", about=about)]
        if vendor:
            out.append(await to_vendor(c, vendor, x.asset, f"still not working after the repair ({x.problem})", about))
        return out + [Outbound(m.address, f"{me.name} says that {name} is still not working. {result}", about=about) for m in others]

    async def the_others(self, c, me: Caller, x, data: dict) -> None:
        """"It works" was said of a machine with two complaints: the other one is asked about next."""
        if "words" in data:
            for y in await queries.unfinished(c, me):
                if y.asset == x.asset and y.id != x.id:
                    await drafts.start(c, me, self.name, {"complaint": y.id, "said": "", "as": queries.stamp(y)}, nth=y.id)

    @staticmethod
    def not_working(name: str, vendor, data: dict) -> Ready:
        tell = bool(vendor and vendor.messages_ok and vendor.address)
        ask = f"Shall I tell {vendor.name} again?" if tell else "Shall I keep it open and tell the managers?"
        return Ready(f"{name} is still not working. {ask}", data | {"tell": tell})


class Fix(_Repair):
    """For staff. Their yes asks a manager to close it."""
    name, roles = "complaints.fix", ("staff",)

    async def ready(self, c, me, x, name, vendor, data) -> Ask | Ready:
        if "vendor_says" in data and "works" not in data:
            return Ask("works", f"{data['vendor_says']} says that {name} is repaired. Is it working now?", no_is_answer=True)
        if data.get("works") is False:
            return self.not_working(name, vendor, data)
        told = rules.names([m.name for m in await people.managers(c)] or ["the manager"])
        return Ready(f"{name} is working again. Shall I ask {told} to close it?", data, agreed="works" in data)

    @staticmethod
    def answer(data, field, text) -> dict | None:
        works = {"yes": True, "no": False}.get(text, state.works(text))
        return {**data, "works": works} if works is not None else None

    async def apply(self, c, me, data) -> list[Outbound]:
        x = await queries.get(c, data["complaint"])
        name = await _name(c, x)
        if data.get("works") is False:
            return await self.tell_again(c, me, x, name, data)
        managers = await people.managers(c)
        await queries.move(c, x, "fixed")
        out = [Outbound(me.address, f"Good. I am asking {rules.names([m.name for m in managers])} to close it." if managers else "Good. I have noted it.",
                        about={"complaint": x.id})]
        own = {"own": True} if _not_them(x, data) else {}
        for m in managers:
            out += await drafts.ask(c, me, m, "complaints.close", own | {"complaint": x.id, "staff_says": me.name, "as": queries.stamp(await queries.get(c, x.id))})
        await self.the_others(c, me, x, data)
        return out


class Close(_Repair):
    """For a manager. If a vendor was sent, what they charged is asked first: the answer closes it."""
    name, roles = "complaints.close", ("manager",)

    async def ready(self, c, me, x, name, vendor, data) -> Ask | Ready:
        if data.get("works") is False:
            return self.not_working(name, vendor, data)
        who = data.get("staff_says") or data.get("vendor_says")
        good = f"{who} says that {name} is working." if who and not data.get("seen") else f"Good, {name} is working."
        asked = vendor and (x.told_at or x.visit_day)
        came = asked and not _not_them(x, data)
        if not asked and data.get("amount") is None:
            return Ready(f"{good} Shall I close it?", data)
        if data.get("amount") == "?":
            return Ready(f"{good} Shall I close it, with the cost not known?", data, agreed=True)
        if data.get("amount") is None:
            if data.get("charged"):
                return Ask("amount", f"How much did {vendor.name} charge for {name}?{await _under(c, x, vendor)}" if came else f"How much did the repair of {name} cost?", quick=NO_PRICE)      # a "no" here leaves it open: it is no price
            good += await _under(c, x, vendor) if came else ""
            if came and x.quote and x.quote_ok:
                return Ask("quote", f"{good} Did {vendor.name} charge the {money.say(x.quote)} you agreed to? I will close it after your answer.", no_is_answer=True)
            return Ask("amount", f"{good} Did {f'{vendor.name} charge' if came else 'the repair cost'} anything? I will close it after your answer.", no_is_answer=True)
        paid = "nothing" if float(data["amount"]) == 0 else money.say(data["amount"])
        cost = f"{vendor.name} charged {paid}" if came else f"The repair cost {paid}"       # they may have mended it themselves
        return Ready(f"{good} {cost}. Shall I close it?", data, agreed="asked" in data)

    @staticmethod
    def answer(data, field, text) -> dict | None:
        if text == "yes":
            return {**data, "charged": True}
        if text != "no" and state.works(text) is False and not (money.price(text) and state.was(text)):
            return {**data, "works": False}
        cost = "0" if text == "no" else money.told(text)
        if cost is not None:
            return {**data, "amount": cost, "asked": True}
        if rules.NOT_KNOWN.search(text):
            return {**data, "amount": "?"}
        return {**data, "seen": True} if state.works(text) else None      # "yes, it is fixed now": and the cost?

    async def apply(self, c, me, data) -> list[Outbound]:
        x = await queries.get(c, data["complaint"])
        name = await _name(c, x)
        if data.get("works") is False:
            return await self.tell_again(c, me, x, name, data)
        cost = data.get("amount") if data.get("amount") != "?" else None
        own = _not_them(x, data)
        await queries.move(c, x, "closed", amount=cost)
        if own and x.vendor:
            await queries.give_to(c, x.id, None)         # else the cost would count as theirs
        await self.the_others(c, me, x, data)
        about, note = {"complaint": x.id}, ""
        if cost is not None and x.contract and not own:
            vendor = await vendors.get(c, x.vendor)
            if float(cost) == 0:
                note = " It was covered, so you paid nothing."
            else:
                note = f" {vendor.name} charged {money.say(cost)}, though {name} is under their warranty or AMC. You may want to ask them why."
        raised = [p for p in await people.everyone(c) if p.id in (x.raised_by, *x.also)]
        managers = [m for m in await people.managers(c) if m.id != me.id]
        return [Outbound(me.address, f"Closed: {name}.{note}", about=about), *(Outbound(m.address, f"{me.name} closed {name}.{note}", about=about) for m in managers),
                *(Outbound(p.address, f"{name} is repaired and closed. Thank you.", about=about) for p in raised if p.role == "staff" and p.address)]


def _not_them(x: queries.Complaint, data: dict) -> bool:
    """The vendor we know of did not do this repair: they refused, or it was mended by the people here."""
    return bool(data.get("own") or x.status == "refused" or OWN.search(data.get("said") or ""))


async def candidates(c, me: Caller, data: dict) -> list[queries.Complaint]:
    """Which complaint they can mean: the one we asked about, what their words name, else their own, else all."""
    there = await queries.unfinished(c, me)
    if "complaint" in data:
        return [x for x in there if x.id == data["complaint"]]
    if data.get("words"):
        everything, said = await assets.everything(c), data.get("said", "")
        named = {a.id for a in assets.find(data["words"], everything, said)}
        if not named and not assets.find(said, everything):       # "cancel my complaint": the agent knows which from the talk, and we ask before we act
            named = {a.id for a in assets.find(data["words"], everything)}
        return [x for x in there if x.asset in named]
    return [x for x in there if me.id in (x.raised_by, *x.also)] or there


async def _under(c, x: queries.Complaint, vendor) -> str:
    """They cannot say what is right to pay without knowing this."""
    paper = next((k for k in await cover.papers(c, x.asset) if k.id == x.contract), None) if x.covered else None
    return f" It is under {vendor.name}'s {cover.KINDS[paper.kind]}." if paper else ""


async def _name(c, x: queries.Complaint) -> str:
    """Its name, and which of its faults if there are more."""
    name = (await assets.get(c, x.asset)).name
    return f"{name} ({x.problem})" if await queries.several(c, x.asset) else name
