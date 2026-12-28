"""A vendor's price for a repair: the vendor says that we read it right, then a manager agrees to it or not."""
from decimal import Decimal

from agentkit import drafts
from agentkit.drafts import asking
from agentkit.identity import Caller
from agentkit.messages import Outbound
from agentkit.module import Ask, Gone, Ready
from saathi.modules import assets, people, vendors
from saathi.modules.complaints import money, queries
from saathi.modules.complaints.visit import WHEN, _VendorAnswer, pass_on

STANDS = ("told", "visit")       # a price is of use only while the vendor still has to do it


class Price(_VendorAnswer):
    """Data: said, cost."""
    name = "complaints.price"

    async def ready(self, c, x: queries.Complaint, what: str, data: dict) -> Ready:
        return Ready(f"{what}. You ask {money.say(data['cost'])} for this repair. Is that right?", data)

    @staticmethod
    def declined(data: dict) -> str:
        return "Okay. I have passed on your own words instead."

    async def refused(self, c, me: Caller, data: dict) -> list[Outbound]:
        return (await pass_on(c, me, data["said"]))[1:]

    async def done(self, c, me, all_, name, data, about) -> list[Outbound]:
        await queries.quote(c, data["complaint"], data["cost"])
        out = [Outbound(me.address, "Thank you. I am asking them.", about=about)]
        more = {} if money.amount(data["said"]) else {"said": data["said"][:300]}      # they wrote more than the amount
        for m in await people.managers(c):
            out += await drafts.ask(c, me, m, "complaints.agree", {"complaint": data["complaint"], "vendor": me.id, "cost": data["cost"], **more})
        return out


class Agree:
    """Data: complaint, vendor, cost. ok, once they answered."""
    name, roles = "complaints.agree", ("manager",)

    async def prepare(self, c, me: Caller, data: dict) -> Ask | Ready | Gone:
        x = await queries.get(c, data["complaint"])
        if not x or x.status not in STANDS or x.vendor != data["vendor"] or x.quote != Decimal(data["cost"]) or x.quote_ok is not None:
            return Gone("That price needs no answer any more.")
        firm, name = await vendors.get(c, x.vendor), (await assets.get(c, x.asset)).name
        wrote = f" They wrote: \"{data['said'].replace(chr(34), chr(39))}\"." if data.get("said") else ""
        free = f" {name} is under their warranty or AMC, so you may want to ask them why." if x.contract and x.covered else ""
        question = f"{firm.name} asks {money.say(data['cost'])} to repair {name} ({x.problem}).{wrote}{free} Do you agree to this price?"
        return Ready(question, data, agreed=True) if "ok" in data else Ask("ok", question, no_is_answer=True)

    async def read(self, c, me: Caller, data: dict, field: str, text: str) -> dict | None:
        said = {"yes": True, "no": False}.get(text)
        return {**data, "ok": said} if said is not None and not asking(text) else None

    async def apply(self, c, me: Caller, data: dict) -> list[Outbound]:
        x = await queries.get(c, data["complaint"])
        await queries.quote(c, x.id, data["cost"], data["ok"])
        firm, name = await vendors.get(c, x.vendor), (await assets.get(c, x.asset)).name
        cost, about = money.say(data["cost"]), {"complaint": x.id}
        place = await queries.place(c)
        if data["ok"]:
            line = f"{place} agrees to {cost} for {name}." + (f" {WHEN}" if x.status == "told" else "")
        else:
            line = f"{place} does not agree to {cost} for {name}. You can write another price."
        others = [m for m in await people.managers(c) if m.id != me.id]
        did = f"{'agreed' if data['ok'] else 'did not agree'} to {cost} from {firm.name} for {name}"
        if not firm.address or not firm.messages_ok:
            told, out = f"{firm.name} gets no messages from me now, so please call them.", []
        else:
            await queries.wait_again(c, x.id)
            told, out = f"I have told {firm.name}.", [Outbound(firm.address, line, about={**about, "request": True})]
        return [Outbound(me.address, f"Okay. {told}", about=about), *out, *(Outbound(m.address, f"{me.name} {did}.", about=about) for m in others)]

    async def waiting(self, c, me: Caller, data: dict) -> str:
        x = await queries.get(c, data["complaint"])
        return f"{(await vendors.get(c, data['vendor'])).name} has named a price for {(await assets.get(c, x.asset)).name}. I will ask you about it after you answer this:"

    async def lapsed(self, c, me: Caller, data: dict) -> list[Outbound]:
        firm, x = await vendors.get(c, data["vendor"]), await queries.get(c, data["complaint"])
        line = f"Nobody has answered {firm.name}, who asks {money.say(data['cost'])} to repair {(await assets.get(c, x.asset)).name}. Please call them."
        return [Outbound(m.address, line, about={"complaint": x.id}) for m in await people.managers(c)]
