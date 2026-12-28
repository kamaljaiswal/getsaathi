"""Writing to a vendor again, from the panel. The manager reads the whole message first."""
from agentkit.identity import Caller
from agentkit.messages import Outbound
from agentkit.module import Gone, Ready
from saathi.modules import assets, people, vendors
from saathi.modules.complaints import queries, rules


class Remind:
    """Data: complaint, and `as`: how it stood when they pressed the button."""
    name, roles = "complaints.nudge", ("manager",)

    async def prepare(self, c, me: Caller, data: dict) -> Ready | Gone:
        x = await queries.get(c, data["complaint"])
        if not x or queries.stamp(x) != data["as"] or not rules.may_move(x.status, "told"):
            return Gone("That has changed meanwhile, so I have not sent anything.")
        vendor = await vendors.get(c, x.vendor) if x.vendor else None
        if not vendor or not vendor.messages_ok or not vendor.address:
            return Gone(f"I cannot write to {vendor.name if vendor else 'a vendor'} about this. Please call them.")
        asset = await assets.get(c, x.asset)
        text = rules.to_vendor(vendor.name, await queries.place(c), assets.in_full(asset), x.problem, again=x.told_at is not None, urgent=x.urgent,
                               contact=(await people.get(c, x.raised_by)).name)
        return Ready(f"{vendor.name} will get this message: \"{text}\" Shall I send it?", {**data, "text": text, "vendor": vendor.id})

    async def read(self, c, me, data, field, text) -> None:
        return None

    async def apply(self, c, me: Caller, data: dict) -> list[Outbound]:
        about = {"complaint": data["complaint"]}
        await queries.move(c, await queries.get(c, data["complaint"]), "told")
        vendor = await vendors.get(c, data["vendor"])
        return [Outbound(vendor.address, data["text"], about={**about, "request": True}),
                Outbound(me.address, f"Done. I have written to {vendor.name}.", about=about)]
