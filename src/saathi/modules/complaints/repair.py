"""It is working again: staff say so, a manager closes it."""
from agentkit import drafts
from agentkit.identity import Caller
from agentkit.messages import Outbound
from agentkit.module import Ask, Gone, Ready
from saathi.modules import assets, people, vendors
from saathi.modules.complaints import money, queries, rules
from saathi.modules.complaints.actions import to_vendor

CLOSED = "That one is already closed."
NOT = set("not nahi nahin still illa again agtilla aagtilla नहीं ಇಲ್ಲ".split())
WORKS = set("working work starting running cooling fixed repaired stopped broken bad same kharab band chal chalu theek agtilla aagtilla sari चल ठीक ಸರಿ".split())


class _Repair:
    """Data: words, said; complaint, once we know which. vendor_says, staff_says: who told us, if we ask."""

    async def prepare(self, c, me: Caller, data: dict) -> Ask | Ready | Gone:
        found = await candidates(c, me, data)
        if not found:
            return Gone(CLOSED)
        everything = {a.id: a for a in await assets.everything(c)}
        if len({x.asset for x in found}) > 1:
            return Ask("complaint", assets.which([a for a in everything.values() if a.id in {x.asset for x in found}]))
        x = found[0]
        vendor = await vendors.get(c, x.vendor) if x.vendor else None
        return await self.ready(c, me, x, everything[x.asset].name, vendor, {**data, "complaint": x.id})

    async def read(self, c, me: Caller, data: dict, field: str, text: str) -> dict | None:
        if field == "complaint":
            found = await candidates(c, me, data)
            ids = {x.asset for x in found}
            one = assets.pick(text, [a for a in await assets.everything(c) if a.id in ids])
            return {**data, "complaint": next(x.id for x in found if x.asset == one.id)} if one else None
        return self.answer(data, field, text)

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
        works = {"yes": True, "no": False}.get(text, False if says_broken(text) else None)
        return {**data, "works": works} if works is not None else None

    async def apply(self, c, me, data) -> list[Outbound]:
        x = await queries.get(c, data["complaint"])
        name = (await assets.get(c, x.asset)).name
        if data.get("works") is False:
            return await self.tell_again(c, me, x, name, data)
        managers = await people.managers(c)
        await queries.move(c, x, "fixed")
        out = [Outbound(me.address, f"Good. I am asking {rules.names([m.name for m in managers])} to close it." if managers else "Good. I have noted it.",
                        about={"complaint": x.id})]
        for m in managers:
            out += await drafts.ask(c, me, m, "complaints.close", {"complaint": x.id, "staff_says": me.name})
        return out


class Close(_Repair):
    """For a manager. If a vendor was sent, what they charged is asked first: the answer closes it."""
    name, roles = "complaints.close", ("manager",)

    async def ready(self, c, me, x, name, vendor, data) -> Ask | Ready:
        if data.get("works") is False:
            return self.not_working(name, vendor, data)
        who = data.get("staff_says") or data.get("vendor_says")
        good = f"{who} says that {name} is working." if who else f"Good, {name} is working."
        came = vendor and (x.told_at or x.visit_day)
        if not came:
            return Ready(f"{good} Shall I close it?", data)
        if data.get("amount") == "?":
            return Ready(f"{good} Shall I close it, with the cost not known?", data, agreed=True)
        if data.get("amount") is None:
            if data.get("charged"):
                return Ask("amount", f"How much did {vendor.name} charge?", no_is_answer=True)
            return Ask("amount", f"{good} I will close it once you tell me: did {vendor.name} charge anything?", no_is_answer=True)
        cost = "charged nothing" if float(data["amount"]) == 0 else f"charged {money.say(data['amount'])}"
        return Ready(f"{good} {vendor.name} {cost}. Shall I close it?", data, agreed="asked" in data)

    @staticmethod
    def answer(data, field, text) -> dict | None:
        if text == "yes":
            return {**data, "charged": True}
        cost = "0" if text == "no" else money.amount(text)
        if cost is not None:
            return {**data, "amount": cost, "asked": True}
        if says_broken(text):
            return {**data, "works": False}
        return {**data, "amount": "?"} if rules.NOT_KNOWN.search(text) else None

    async def apply(self, c, me, data) -> list[Outbound]:
        x = await queries.get(c, data["complaint"])
        name = (await assets.get(c, x.asset)).name
        if data.get("works") is False:
            return await self.tell_again(c, me, x, name, data)
        cost = data.get("amount") if data.get("amount") != "?" else None
        await queries.move(c, x, "closed", amount=cost)
        about, note = {"complaint": x.id}, ""
        if cost is not None and x.contract:
            vendor = await vendors.get(c, x.vendor)
            if float(cost) == 0:
                note = " It was covered, so you paid nothing."
            else:
                note = f" {vendor.name} charged {money.say(cost)}, though {name} is under their warranty or AMC. You may want to ask them why."
        raised = [await people.get(c, id) for id in dict.fromkeys((x.raised_by, *x.also))]
        managers = [m for m in await people.managers(c) if m.id != me.id]
        return [Outbound(me.address, f"Closed: {name}.{note}", about=about), *(Outbound(m.address, f"{me.name} closed {name}.{note}", about=about) for m in managers),
                *(Outbound(p.address, f"{name} is repaired and closed. Thank you.", about=about) for p in raised if p.role == "staff" and p.address)]


async def candidates(c, me: Caller, data: dict) -> list[queries.Complaint]:
    """Which complaint they can mean: the one we asked about, what their words name, else their own, else all."""
    there = await queries.unfinished(c, me)
    if "complaint" in data:
        return [x for x in there if x.id == data["complaint"]]
    if data.get("words"):
        named = {a.id for a in assets.find(data["words"], await assets.everything(c), data.get("said", ""))}
        return [x for x in there if x.asset in named]
    return [x for x in there if me.id in (x.raised_by, *x.also)] or there


def says_broken(text: str) -> bool:
    """"Still not working". Only asked about a machine that should work now."""
    said = set(drafts.split(text))
    return bool(said & NOT and said & WORKS)
