"""Asking a vendor to repair what is already reported, covered or not. The manager reads the whole message first."""
from agentkit.drafts import split
from agentkit.identity import Caller
from agentkit.messages import Outbound
from agentkit.module import Ask, Gone, Ready
from saathi.modules import assets, cover, people, vendors
from saathi.modules.complaints import queries, rules
from saathi.modules.complaints.cancel import called_off


ASKING = set("""vendor ping ask tell call message contact inform please kindly them they to about for the it this that and repair repairs fix check come see look a is remind reminder again still yet him her ko bolo bol batao bata do karo kar
urgent urgently asap mark make set connect reach arrange get send amc warranty company service can could you""".split())
ANYBODY = set("the our a an my amc warranty vendor vendors company service repair guy guys person people man men them they".split())


class AskVendor:
    """Data: words, vendor (a name), note. Added on the way: asset, firm (their choices), complaint, text."""
    name, roles = "complaints.ask", ("manager",)

    async def prepare(self, c, me: Caller, data: dict) -> Ask | Ready | Gone:
        everything = await assets.everything(c)
        waiting = {x.asset: x for x in reversed(await queries.unfinished(c, me)) if rules.may_move(x.status, "told")}
        found = [a for a in everything if a.id == data.get("asset")] or assets.find(data.get("words", ""), everything)
        if len(found) != 1:
            offered = found or [a for a in everything if a.id in waiting]
            if not offered:
                return Gone("Nothing is reported that waits for a vendor. Tell me what is wrong first.")
            if len(offered) > 1 or found:
                return Ask("asset", assets.which(offered))
            found = offered
        asset = found[0]
        x = waiting.get(asset.id)
        if "as" in data:                                 # we offered this ourselves: is it still so?
            x = await queries.get(c, data["complaint"])
            if not x or queries.stamp(x) != data["as"]:
                return Gone(f"That has changed since I asked, so I have not written to anybody about {asset.name}.")
        if not x:
            return Gone(f"Nothing about {asset.name} waits for a vendor. If it is broken, tell me what is wrong first.")
        firm = await _firm(c, data, x, asset.id)
        if not firm:
            return Ask("firm", f"Which vendor shall I ask to repair {asset.name}?", quick=tuple(v.name for v in await vendors.everyone(c) if v.messages_ok and v.address))
        if not firm.messages_ok or not firm.address:
            return Gone(f"{firm.name} has not agreed to get messages from me, so please call them. If they agree to it, send me their number here.")
        covered = (await cover.decide(c, asset.id, x.part, firm.id)).answer == "covered"
        place, urgent = await queries.place(c), x.urgent or bool(data.get("urgent"))
        text = rules.to_vendor(firm.name, place, assets.in_full(asset), x.problem, again=x.told_at is not None and x.vendor == firm.id, urgent=urgent,
                               contact=(await people.get(c, x.raised_by)).name)
        known = f"{asset.name} {asset.tag} {asset.place or ''} {firm.name} {x.problem}"         # they added nothing: no note is made up for them
        if _says_more(data.get("note", ""), known) and _says_more(data.get("said", data.get("note", "")), known):
            text += f" {me.name} adds: \"{rules.tidy(data['note'])}\"."
        cost = "" if covered else f" It is not under {firm.name}'s warranty or AMC, so they may charge."
        before = await _before(c, x, firm.id)
        tell = bool(before and before.messages_ok and before.address)
        off = "" if not before else f" I will tell {before.name} not to come." if tell else f" {before.name} gets no messages from me, so please tell them not to come."
        whole, opening = (t.replace('"', "'") for t in (text, rules.hello(firm.name, place)))
        spoken = whole.removeprefix(opening).replace(assets.in_full(asset), asset.name).strip()
        warned = cost.replace(" It is", f"{asset.name} is", 1)       # for the ear: the thing is named once, and who we are is left out
        short = f"{warned} {firm.name} will get this message: \"{spoken}\"{off} Shall I send it?".strip()
        return Ready(f"{asset.name}: {x.problem}.{cost} {firm.name} will get this message: \"{whole}\"{off} Shall I send it?",
                     data | {"asset": asset.id, "complaint": x.id, "firm": firm.id, "text": text, "short": short})

    async def read(self, c, me: Caller, data: dict, field: str, text: str) -> dict | None:
        if field == "asset":
            one = assets.pick(text, await assets.everything(c))
            return {**data, "asset": one.id} if one else None
        named = [v for v in await vendors.everyone(c) if v.name.lower() in text.lower()]
        return {**data, "firm": named[0].id} if len(named) == 1 else None

    async def apply(self, c, me: Caller, data: dict) -> list[Outbound]:
        about = {"complaint": data["complaint"]}
        x, firm = await queries.get(c, data["complaint"]), await vendors.get(c, data["firm"])
        before = await _before(c, x, firm.id)
        await queries.move(c, x, "told")
        if data.get("urgent"):
            await queries.hurry(c, data["complaint"])
        await queries.give_to(c, data["complaint"], data["firm"])
        if x.vendor != firm.id:                          # the paper was the other one's: this one may have their own, or none
            d = await cover.decide(c, x.asset, x.part, firm.id)
            await queries.covered_by(c, x.id, d.contract.id if d.contract and d.answer != "none" else None, {"covered": True, "none": False}.get(d.answer))
        out, also = [Outbound(firm.address, data["text"], about={**about, "request": True})], ""
        if before and before.messages_ok and before.address:
            also = f" I have told {before.name} not to come."
            out.append(Outbound(before.address, await called_off(c, x, before), about={**about, "off": before.id}))
        return [*out, Outbound(me.address, f"Done. I have written to {firm.name}.{also}", about=about)]


def names_nobody(vendor: str) -> bool:
    """Only "the AMC vendor": then it is whoever has it, or had it last."""
    return not set(split(vendor)) - ANYBODY


def _says_more(note: str, names: str) -> bool:
    """Is there more in it than "ask them to repair it"? That the message says already."""
    return bool(set(split(note)) - ASKING - set(split(names)))


async def _before(c, x: queries.Complaint, firm: int):
    """Another vendor who still thinks that this repair is theirs, if there is one."""
    return await vendors.get(c, x.vendor) if x.vendor and x.vendor != firm and x.status in ("told", "visit") else None


async def _firm(c, data: dict, x: queries.Complaint, asset: int):
    """The one they chose or named; else whoever has it; else who last gave this thing a warranty or an AMC."""
    firms = await vendors.everyone(c)
    if data.get("firm"):
        return next((v for v in firms if v.id == data["firm"]), None)
    said = data.get("vendor", "").strip()
    if said and not names_nobody(said):
        return vendors.named(said, firms)
    last = x.vendor or next((k.vendor for k in await cover.papers(c, asset)), None)
    return next((v for v in firms if v.id == last), None)
