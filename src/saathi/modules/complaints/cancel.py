"""A report that is not needed any more: made by mistake, or no longer wanted. Not the same as "it works again"."""
from agentkit.identity import Caller
from agentkit.messages import Outbound
from agentkit.module import Ready
from saathi.modules import assets, people, vendors
from saathi.modules.complaints import queries, rules
from saathi.modules.complaints.repair import _name, _Repair, candidates


async def called_off(c, x: queries.Complaint, vendor) -> str:
    """What a vendor reads who need not come any more. Called once it is no longer theirs."""
    asset = await assets.get(c, x.asset)
    more = any(y.asset == x.asset for y in await queries.waiting(c, vendor.id))        # something else is still wrong with it
    where = f"{asset.name}, {asset.place}" if asset.place else asset.name
    text = f"This repair is not needed any more: {where}: {x.problem}." + (" The other repair of it is still needed." if more else " Please do not come for it.")
    return f"{rules.hello(vendor.name, await queries.place(c))} {text}"


class Cancel(_Repair):
    """Staff take back what they reported; a manager, any report."""
    name, roles = "complaints.cancel", ("staff", "manager")

    async def fits(self, c, me: Caller, data: dict) -> list[queries.Complaint]:
        return [x for x in await candidates(c, me, data) if x.status != "fixed" and (me.role == "manager" or me.id in (x.raised_by, *x.also))]

    async def ready(self, c, me, x, name, vendor, data) -> Ready:
        tell = bool(vendor and x.status in ("told", "visit") and vendor.messages_ok and vendor.address)
        call = bool(vendor and x.status in ("told", "visit") and not tell)
        more = f" I will tell {vendor.name} that it is not needed." if tell else f" {vendor.name} gets no messages from me, so please call them." if call else ""
        what = name if x.problem in name else f"{name}: {x.problem}"
        return Ready(f"{what}. I will cancel this report without a repair.{more} Shall I do that?", data | {"tell": tell, "as": queries.stamp(x)})

    async def apply(self, c, me, data) -> list[Outbound]:
        x = await queries.get(c, data["complaint"])
        name, about = await _name(c, x), {"complaint": x.id}
        await queries.move(c, x, "cancelled")
        out = [Outbound(me.address, f"Done. The report about {name} is cancelled.", about=about)]
        if data["tell"]:
            vendor = await vendors.get(c, x.vendor)
            out.append(Outbound(vendor.address, await called_off(c, x, vendor), about={**about, "request": True}))
        hear = [p for p in await people.everyone(c) if p.address and p.id != me.id and (p.role == "manager" or p.id in (x.raised_by, *x.also))]
        return out + [Outbound(p.address, f"{me.name} cancelled the report about {name}: {x.problem}.", about=about) for p in hear]
