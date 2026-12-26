"""An admin gives a vendor's number in the chat. One question: may we write to them? Only a yes saves it."""
from agentkit.identity import Caller
from agentkit.messages import Outbound
from agentkit.module import Ask, Gone, Ready
from saathi.modules.vendors import queries


class Connect:
    """Data: address, checked before by whoever starts it. vendor, once we know which."""
    name, roles = "vendors.connect", ("manager",)

    async def prepare(self, c, me: Caller, data: dict) -> Ask | Ready | Gone:
        there = await queries.everyone(c)
        v = next((v for v in there if v.id == data.get("vendor")), None)
        if any(o.address == data["address"] and (not v or o.id != v.id) for o in there):
            return Gone("That number is already another vendor's." if v else "That number is already a vendor's.")
        if not v:
            return Ask("vendor", f"Whose number is it? The vendors I know are {', '.join(o.name for o in there)}.") if there else Gone("There is no vendor on record yet.")
        if v.address == data["address"] and v.messages_ok:
            return Gone(f"{v.name} gets messages from me on that number already.")
        return Ready(f"{v.name}, on the number ending {data['address'][-4:]}: have they agreed to get messages from me? I will save it after your yes.", data)

    async def read(self, c, me: Caller, data: dict, field: str, text: str) -> dict | None:
        v = queries.named(text, await queries.everyone(c))
        return {**data, "vendor": v.id} if v else None

    @staticmethod
    def declined(data: dict) -> str:
        return "Okay, I have not saved the number. Send it to me again when they have agreed."

    async def apply(self, c, me: Caller, data: dict) -> list[Outbound]:
        v = await queries.get(c, data["vendor"])
        await queries.change(c, v.id, v.name, v.language, data["address"], True, v.calls_ok and v.address == data["address"])
        return [Outbound(me.address, f"Saved. {v.name} gets messages from me now. Please ask them to write \"hello\" to me first: "
                                     "I can only write to somebody within a day after their last message.")]
