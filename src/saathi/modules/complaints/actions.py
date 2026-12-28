"""The changes a person can agree to."""
from agentkit.drafts import asking, split
from agentkit.identity import Caller
from agentkit.messages import Outbound
from agentkit.module import Ask, Gone, Ready
from agentkit.storage import db
from saathi.modules import assets, cover, people, vendors
from saathi.modules.complaints import queries, rules, unlisted

FEW = 4                          # with so few machines, name them all


class ReportFault:
    """Data in: words, problem, part, said. Added on the way: asset, vendor (their choices), told (they said what is wrong)."""
    name, thing = "complaints.report", "words"
    roles = ("staff", "manager")

    async def prepare(self, c, me: Caller, data: dict) -> Ask | Ready:
        everything = await assets.everything(c)
        if await assets.from_source(c, data.get("source")):
            return Gone(f"{unlisted.tidy(data)} is already added, and the fault is noted.")
        found = _find(data, everything)
        if not found and unlisted.named(data, everything):
            return await unlisted.prepare(c, me, data)
        if len(found) > 1 and data.get("unsure"):
            return await unlisted.unsure(c, me, data, found)
        if len(found) != 1:
            return Ask("asset", assets.which(_offered(found, everything)))
        asset = found[0]
        name, there = _name(asset, everything), assets.where(asset, everything)
        problem = data.get("problem", "") if data.get("told") else rules.problem_from(
            data.get("problem", ""), data.get("said", ""), " ".join([asset.name, asset.tag, asset.place or "", *asset.also_called]))
        before = data.get("instead_of", {}).get("problem", "")
        if not problem and before:                       # they corrected only the machine: what is wrong they have told already
            problem, data = before, {**data, "told": True}
        if not problem:
            return Ask("problem", f"What is wrong with {name}?")
        others = [m for m in await people.managers(c) if m.id != me.id]
        part = data.get("part") or ""
        if part.lower() not in problem.lower():
            problem = f"{problem} ({part})"
        base = {k: data[k] for k in ("words", "said", "told", "chosen", "urgent") if k in data} | {
            "asset": asset.id, "problem": problem, "part": part}
        before = [x for x in await queries.open_on(c, asset.id) if x.status != "fixed"]      # broken again is a new report
        for one in before:
            if rules.same(one.problem, problem):
                return await self._again(c, me, base, one, name, others, there)
        return await self._new(c, base, name, others, before[0] if before else None, there)

    async def _again(self, c, me: Caller, base: dict, before: queries.Complaint, name: str, others: list[Caller], there: str) -> Ready:
        hurry = " that it is urgent" if base.get("urgent") else ""
        what = f"already reported this ({name}: {before.problem})."
        base |= {"complaint": before.id, "name": name, "all": rules.together(before.problem, base["problem"])}
        vendor = await vendors.get(c, before.vendor) if before.vendor and before.status == "open" else None
        if vendor and vendor.messages_ok and vendor.address:      # our first message did not reach them
            who = "You" if me.id == before.raised_by else (await people.get(c, before.raised_by)).name
            return Ready(f"{who} {what} {there + " " if there else ""}{vendor.name} did not get my message. Shall I try again?", base | {"do": "again", "vendor": vendor.id})
        if me.id != before.raised_by and me.id not in before.also:
            who = await people.get(c, before.raised_by)
            return Ready(f"{who.name} {what} Shall I add you to it{', and say that it is urgent' if base.get('urgent') else ''}?", base | {"do": "join"})
        ask = f"Shall I {'tell' if hurry else 'remind'} {rules.names([m.name for m in others])}{hurry}?" if others else "Shall I note that it is still not repaired?"
        return Ready(f"You {what} {ask}", base | {"do": "remind"})

    async def _new(self, c, base: dict, name: str, others: list[Caller], before: queries.Complaint | None, there: str) -> Ask | Ready:
        d, part = await _decide(c, base["asset"], base["part"], base["problem"], base.get("chosen"))
        says = cover.phrase(d, part or None)
        if d.answer == "choose":
            return Ask("vendor", f"{says} Which of them shall I tell?")
        vendor = d.vendor if d.answer in ("covered", "unsure") else None
        tell = bool(vendor and vendor.messages_ok and vendor.address)
        told = rules.names([m.name for m in others]) if others else ""
        hurry = " that it is urgent" if base.get("urgent") else ""
        if tell:
            ask = f"Shall I tell {vendor.name}{hurry}?"
        else:
            if vendor:
                says += f" {vendor.name} has not agreed to get messages from me, so please call them."
            ask = f"Shall I note this fault{hurry and ' as urgent'} and tell {told}?" if told else f"Shall I note this fault{hurry and ' as urgent'}?"
        also = f" This is apart from what is already reported: {before.problem}." if before else ""
        return Ready(" ".join(x for x in (f"{name}: {base['problem']}.{also}", there, says, ask) if x), base | {
            "do": "report", "part": part, "name": name, "says": says, "tell": tell, "vendor": vendor.id if vendor else None,
            "contract": d.contract.id if d.contract else None, "covered": {"covered": True, "none": False}.get(d.answer)})

    async def read(self, c, me: Caller, data: dict, field: str, text: str) -> dict | None:
        if field == "asset":
            return _read_asset(data, text, await assets.everything(c))
        if field == "vendor":
            asset = _find(data, await assets.everything(c))[0].id
            d, _ = await _decide(c, asset, data.get("part") or "", data["problem"])
            named = [v.id for v in d.options if v.name.lower() in text.lower()]
            return {**data, "chosen": named[0]} if len(named) == 1 and not asking(text) else None
        everything = await assets.everything(c)
        if not _find(data, everything):
            return None
        if assets.names_another(text, _find(data, everything)[0], everything):
            return None                                  # "no, not this, the hall one": about another machine
        return {**data, "problem": rules.tidy(text), "told": True} if rules.is_answer(text) else None

    async def refused(self, c, me: Caller, data: dict) -> list[Outbound]:
        return await people.say_refused(c, me, data, f"adding {unlisted.tidy(data)}")

    async def lapsed(self, c, me: Caller, data: dict) -> list[Outbound]:
        return await people.say_lapsed(c, data, f"adding {unlisted.tidy(data)}")

    async def apply(self, c, me: Caller, data: dict) -> list[Outbound]:
        if data["do"] in ("unlisted", "unsure"):
            return await unlisted.apply(c, me, data, next_step)
        others = [m for m in await people.managers(c) if m.id != me.id]
        about, name = {"complaint": data.get("complaint")}, data.get("name")
        if "all" in data:
            await queries.describe(c, data["complaint"], data["all"])
        if data.get("urgent") and data.get("complaint"):
            await queries.hurry(c, data["complaint"])
        urgent = " It is urgent." if data.get("urgent") else ""
        if data["do"] == "again":
            await queries.move(c, await queries.get(c, data["complaint"]), "told")
            vendor = await vendors.get(c, data["vendor"])
            return [await to_vendor(c, vendor, data["asset"], data["all"], about, bool(urgent)), Outbound(me.address, f"Done. I have told {vendor.name}.", about=about)]
        if data["do"] == "join":
            await queries.join(c, me, data["complaint"])
            line = f"{me.name} also reported {name}: {data['problem']}.{urgent}"
            return [Outbound(me.address, "Done. I have added you to it.", about=about), *(Outbound(m.address, line, about=about) for m in others)]
        if data["do"] == "remind":
            await db.log(c, me, "complaints.remind", complaint=data["complaint"])
            done = f"I have reminded {rules.names([m.name for m in others])}." if others else "I have noted it."
            line = f"{me.name} says that {name} is still not repaired: {data['problem']}.{urgent}"
            return [Outbound(me.address, f"Done. {done}", about=about), *(Outbound(m.address, line, about=about) for m in others)]

        about = {"complaint": await queries.add(c, me, data)}
        vendor = await vendors.get(c, data["vendor"]) if data["vendor"] else None
        out = []
        if data["tell"]:
            out.append(await to_vendor(c, vendor, data["asset"], data["problem"], about, bool(urgent)))
            done = result = f"I have told {vendor.name}."
        else:
            done = f"I have noted the fault{' and told ' + rules.names([m.name for m in others]) if others else ''}."
            result = data["says"]
            step = f"Please call {vendor.name}." if vendor else await next_step(c, data["asset"])
            if me.role == "manager" or vendor:
                done += f" {step}"
            if not vendor:                               # a vendor who gets no messages is named in `says` already
                result += f" {step}"
        out.append(Outbound(me.address, f"Done. {done}", about=about))
        return out + [Outbound(m.address, f"{me.name} reported a fault. {name}: {data['problem']}.{urgent} {result}", about=about) for m in others]


async def next_step(c, asset: int) -> str:
    """For an admin, when no warranty or AMC says who repairs it: nobody has been told, so what now?"""
    firms = [v for v in await vendors.everyone(c) if v.messages_ok and v.address]
    last = next((k.vendor for k in await cover.papers(c, asset)), None)
    if before := next((v for v in firms if v.id == last), None):
        return f"No vendor has been told yet. {before.name} covered it before: tell me to ask them, or name another vendor."
    if firms:
        return f"No vendor has been told yet. Name one, such as {' or '.join(v.name for v in firms[:2])}, and I will ask them to repair it."
    return "No vendor has been told yet, and I cannot write to any. Please call one, and tell me when it is repaired."


async def to_vendor(c, vendor, asset: int, problem: str, about: dict, urgent: bool = False) -> Outbound:
    machine, raised = assets.in_full(await assets.get(c, asset)), (await queries.get(c, about["complaint"])).raised_by
    contact = (await people.get(c, raised)).name         # they take whoever comes to the machine
    return Outbound(vendor.address, rules.to_vendor(vendor.name, await queries.place(c), machine, problem, urgent=urgent, contact=contact), about={**about, "request": True})


async def not_told(c, message: Outbound, certain: bool) -> list[Outbound]:
    """Our message to a vendor did not go, or may not have. Those who read "I have told them" must hear of it."""
    if "off" in message.about:                           # somebody else has it now: only the first one may still come
        before, x = await vendors.get(c, message.about["off"]), await queries.get(c, message.about["complaint"])
        name = (await assets.get(c, x.asset)).name
        what = "did not get my message" if certain else "may not have got my message"
        return [Outbound(m.address, f"{before.name} {what} that they need not come for {name}. Please call them.", about={"complaint": x.id}) for m in await people.managers(c)]
    x = await queries.get(c, message.about["complaint"]) if "request" in message.about else None
    vendor = await vendors.get(c, x.vendor) if x and x.vendor else None
    if not vendor or vendor.address != message.to:
        return []
    if certain:
        await queries.back_to_open(c, x.id)
    asset = await assets.get(c, x.asset)
    what = f"{vendor.name} did not get my message" if certain else f"I am not sure that {vendor.name} got my message"
    tell = {m.address for m in await people.managers(c)} | {(await people.get(c, x.raised_by)).address}
    return [Outbound(to, f"{what} about {asset.name}. Please call them.", about=message.about) for to in sorted(tell)]


async def _decide(c, asset: int, part: str, problem: str, chosen: int | None = None) -> tuple[cover.Decision, str]:
    """"The belt is torn" names a part too, if the paper lists it."""
    d = await cover.decide(c, asset, part or None, chosen)
    if not part and d.contract:
        part = next((p for p in d.contract.parts if set(split(p)) <= set(split(problem))), "")
        if part:
            d = await cover.decide(c, asset, part, chosen)
    return d, part


def _find(data: dict, everything: list[assets.Asset]) -> list[assets.Asset]:
    """What we know so far: their choice, or what the words fit."""
    chosen = [a for a in everything if a.id == data.get("asset")]
    if chosen:
        return chosen
    found = assets.find(data.get("words", ""), everything, data.get("said", ""))
    wrong = data.get("instead_of", {}).get("asset")        # "not that one, this one" may name both
    return [a for a in found if a.id != wrong] if len(found) > 1 else found


def _offered(found: list[assets.Asset], everything: list[assets.Asset]) -> list[assets.Asset]:
    """What the question names. Nothing fits: all, if they are few."""
    return found or (everything if 1 < len(everything) <= FEW else [])


def _read_asset(data: dict, text: str, everything: list[assets.Asset]) -> dict | None:
    offered = _offered(_find(data, everything), everything)
    tagged, alone = assets.by_tag(text, everything)
    if len(tagged) == 1 and tagged[0] not in offered:    # an ID is always that one; with more words it is another fault
        return {**data, "asset": tagged[0].id} if alone else None
    if offered and assets.UNKNOWN.search(text):
        return {**data, "unsure": True}
    one = assets.pick(text, offered or everything)
    if one:
        return {**data, "asset": one.id}
    if offered or asking(text):
        return None
    found = assets.find(text, everything)
    if len(found) == 1:
        return {**data, "asset": found[0].id}
    return {**data, "words": text, "said": ""} if found else None      # "the fan": now we can ask which


def _name(a: assets.Asset, everything: list[assets.Asset]) -> str:
    """Its name, and where it is if another has the same name."""
    twin = any(b.id != a.id and b.name.lower() == a.name.lower() for b in everything)
    return f"{a.name} ({a.place or a.tag})" if twin else a.name
