"""Before a warranty or an AMC ends, a manager is asked about it. The vendor is written to only after a yes."""
from datetime import date, timedelta

from agentkit import drafts
from agentkit.identity import Caller
from agentkit.messages import Outbound
from agentkit.module import Ask, Gone, MorningLine, Ready
from agentkit.storage import db
from saathi.modules import assets, people, vendors
from saathi.modules.cover import queries, rules

STEPS = (30, 7, 1)               # days before the end


class Renew:
    """Data: contract. step: we asked by ourselves, so many days before the end. Without it, a manager wants it now."""
    name, roles = "cover.renew", ("manager",)

    async def prepare(self, c, me: Caller, data: dict) -> Ask | Ready | Gone:
        k = next((k for k in await queries.papers(c) if k.id == data["contract"]), None)
        if not k:
            return Gone("That paper is not on record any more.")
        if k.asset not in {a.id for a in await assets.everything(c)}:
            return Gone(f"{(await assets.get(c, k.asset)).name} is not here any more, so there is nothing to renew.")
        today, what = await db.today(c), await subject(c, k)
        name, vendor = (await assets.get(c, k.asset)).name, await vendors.get(c, k.vendor)
        newer = await queries.follows(c, k)
        if newer:
            return Gone(f"Nothing to do: {name} is covered until {rules.day(newer, today)}.")
        if k.ends < today:
            return Gone(f"{vendor.name}'s {what} has ended on {rules.day(k.ends, today)}.")
        before = await db.rows(c, "select * from renewal where contract = %s order by step", k.id)
        step = data.get("step")
        now = next((r for r in before if step and r["step"] == step), None)
        if now and now["answer"]:
            return Gone(f"{(await people.get(c, now['asked_by'])).name} has already answered about {vendor.name}'s {what}.")
        left = (k.ends - today).days
        says = (f"{name}: the {rules.KINDS[k.kind]} with {vendor.name} ends "        # so worded that a translation keeps every name
                f"{'today' if not left else 'tomorrow' if left == 1 else f'on {rules.day(k.ends, today)}, which is in {left} days'}.")
        asked = next((r for r in before if r["answer"] == "asked"), None)
        if asked:
            says += f" I asked {vendor.name} on {rules.day(asked['day'], today)}, and no new paper is on record."
        elif k.kind == "warranty":
            says += " Until then repairs are covered, so please tell me now if something is wrong with it."
        again = next((k.ends - timedelta(days=s) for s in STEPS if left > s), None)
        data = {**data, "again": again and rules.day(again, today)}
        if not reach(vendor):
            return Ready(f"{says} {vendor.name} gets no messages from me. Will you call them{' to renew it' if k.kind == 'amc' else ' about an AMC'}?", data)
        want = "what an AMC would cost after that" if k.kind == "warranty" else "to renew it"
        return Ready(f"{says} Shall I ask {vendor.name}{' again' if asked else ''} {want}?", data)

    async def read(self, c, me: Caller, data: dict, field: str, text: str) -> dict | None:
        return None                                      # it asks for nothing but a yes

    async def apply(self, c, me: Caller, data: dict) -> list[Outbound]:
        k = next(k for k in await queries.papers(c) if k.id == data["contract"])
        vendor, what = await vendors.get(c, k.vendor), await subject(c, k)
        after = "When it is renewed, send me a photo of the new warranty card or AMC contract, or tell me the new end date."
        if not reach(vendor):
            await _answer(c, me, data, "call")
            return [Outbound(me.address, f"Good. {after}")]
        await _answer(c, me, data, "asked")
        place, asset = (await db.one(c, "select name from tenant where id = %s", me.tenant))["name"], await assets.get(c, k.asset)
        thing = f"{asset.name}, {asset.place}," if asset.place else asset.name
        price = "What would it cost to renew it for one more year?" if k.kind == "amc" else "What would an AMC cost for one year after that?"
        about = {"renewal": k.id}
        others = [m for m in await people.managers(c) if m.id != me.id and not data.get("step")]      # else they have the same question, and hear it there
        return [Outbound(vendor.address, f"Hello {vendor.name}. This is from {place}. It is about {thing.rstrip(",")}. The {rules.KINDS[k.kind]} with you ends on {rules.day(k.ends, None)}. {price}", about=about),
                Outbound(me.address, f"Done. I have asked {vendor.name}. Their answer will come to you here. {after}"),
                *(Outbound(m.address, f"{me.name} let me ask {vendor.name} about {what}, which ends on {rules.day(k.ends, None)}.") for m in others)]

    def declined(self, data: dict) -> str:
        if not data.get("later"):
            return "Okay, I will not remind you of it again."
        return f"Okay. I will ask you again on {data['again']}." if data.get("again") else "Okay. This was my last reminder, as it ends so soon."

    async def refused(self, c, me: Caller, data: dict) -> list[Outbound]:
        await _answer(c, me, data, "later" if data.get("later") else "no")
        return []


def reach(vendor: vendors.Vendor) -> bool:
    return bool(vendor.messages_ok and vendor.address)


async def subject(c, k: rules.Contract) -> str:
    return f"{rules.KINDS[k.kind]} for {(await assets.get(c, k.asset)).name}"


async def _answer(c, me: Caller, data: dict, answer: str) -> None:
    step = data.get("step") or 0                         # 0: they wanted it themselves
    await c.execute("insert into renewal (tenant, contract, asked_by, step, answer, day) values (%s, %s, %s, %s, %s, %s) on conflict (contract, step)"
                    " do update set answer = excluded.answer, asked_by = excluded.asked_by, day = excluded.day"
                    " where renewal.answer is null or excluded.answer <> 'later'", (me.tenant, data["contract"], me.id, step, answer, await db.today(c)))


def step_of(left: int) -> int | None:
    """Which reminder is due, so many days before the end. One that we missed is not made up for."""
    return min((s for s in STEPS if left <= s), default=None) if left >= 0 else None


async def due(c, retry_now: bool = False) -> list[MorningLine]:
    """What a manager should be asked today, the soonest first. What did not arrive is tried again on the next day, or at once if they are here."""
    today, out, here = await db.today(c), [], {a.id for a in await assets.everything(c)}
    told = {}
    for r in await db.rows(c, "select contract, step, answer, reached, day from renewal"):
        told.setdefault(r["contract"], []).append(r)
    for k in await queries.papers(c):
        left, step = (k.ends - today).days, step_of((k.ends - today).days)
        rows = told.get(k.id, [])
        now = next((r for r in rows if r["step"] == step), None)
        missed = now and not now["reached"] and not now["answer"] and (retry_now or now["day"] < today)
        handled = step and any(r["answer"] == "no" or r["answer"] and (k.ends - r["day"]).days <= step for r in rows)
        if k.asset not in here or step is None or now and not missed or handled or k.covers_rest is False or await queries.follows(c, k):
            continue
        out.append(MorningLine("", left, "cover.renew", {"contract": k.id, "step": step}))
    return sorted(out, key=lambda line: line.rank)


async def was_asked(c, whom: Caller, data: dict) -> None:
    await c.execute("insert into renewal (tenant, contract, asked_by, step, day) values (%s, %s, %s, %s, %s) on conflict (contract, step)"
                    " do update set reached = true, day = excluded.day", (whom.tenant, data["contract"], whom.id, data["step"], await db.today(c)))


async def is_renewed(c, me: Caller) -> None:
    """They tell of a new paper while we ask whether to renew the old one: that answers us, so our question makes way."""
    now = await drafts.current(c, me)
    if now and now.action == Renew.name:
        await drafts.replace_with_new(c, me, now)


async def missed(c) -> bool:
    return bool(await db.one(c, "select 1 as yes from renewal where not reached and answer is null limit 1"))


async def not_told(c, message: Outbound, certain: bool) -> list[Outbound]:
    """Our question did not arrive. A manager is asked again later; if it was for the vendor, a manager must call."""
    k = next((k for k in await queries.papers(c) if k.id == message.about.get("renewal")), None)
    if not k:
        return []
    vendor = await vendors.get(c, k.vendor)
    if message.to != vendor.address:
        if certain and "step" in message.about:
            await c.execute("update renewal set reached = false where contract = %s and step = %s", (k.id, message.about["step"]))
        return []
    what = f"{vendor.name} did not get my message" if certain else f"I am not sure that {vendor.name} got my message"
    return [Outbound(m.address, f"{what} about the {await subject(c, k)}. Please call them.") for m in await people.managers(c)]


async def about(c, id: int) -> str | None:
    """"the AMC for the pump", for a vendor's answer to our question."""
    k = next((k for k in await queries.papers(c) if k.id == id), None)
    return f"the {await subject(c, k)}" if k else None
