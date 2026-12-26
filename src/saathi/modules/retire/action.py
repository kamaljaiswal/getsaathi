"""Sold, scrapped, given away or lost: an admin says so, reads what will happen, and agrees."""
from agentkit.drafts import asking, split
from agentkit.identity import Caller
from agentkit.messages import Outbound
from agentkit.module import Ask, Gone, Ready
from agentkit.storage import db
from saathi.modules import assets, complaints, cover, people, vendors

HOW = {
    "sold": "sold sell sale selling bech becha bechi beche bechna maaridvi maridvi maride बेच बेचा बेची बिक ಮಾರಿದೆ ಮಾರಿದ್ದೇವೆ ಮಾರಾಟ",
    "scrapped": "scrap scrapped scrapping junk junked kabad kabadi kabaad kabaadi discarded disposed thrown threw dumped कबाड़ कबाड़ी ಗುಜರಿ gujari",
    "given": "given gave give gifted gift donated donate donation returned दान दिया ದಾನ",
    "lost": "lost stolen theft missing chori gum kho चोरी खो गुम ಕಳ್ಳತನ ಕಳೆದುಹೋಗಿದೆ kaledu"}


def how_of(text: str) -> str | None:
    """Which of them these words say. None if they say none, or two."""
    said = set(split(text))
    found = [how for how, words in HOW.items() if said & set(words.split())]
    return found[0] if len(found) == 1 and not asking(text) else None


class Retire:
    """Data: words, how, amount ("?": not known). asset: once we know which."""
    name, roles = "retire.thing", ("manager",)
    grows = True

    async def prepare(self, c, me: Caller, data: dict) -> Ask | Ready | Gone:
        everything = await assets.everything(c)
        found = [a for a in everything if a.id == data["asset"]] if data.get("asset") else assets.find(data.get("words", ""), everything)
        if data.get("asset") and not found:
            return Gone("That one is off the list already.")
        if len(found) != 1:
            return Ask("asset", assets.which(found) if found else "Which one has left?")
        [a] = found
        broken = await complaints.open_on(c, a.id)
        if broken:
            return Gone(f"{a.name} still has an open repair: {broken[0].problem}. Please close or cancel it first, then tell me again.")
        data = {**data, "asset": a.id}
        if not data.get("how"):
            return Ask("how", f"What happened to {a.name}: was it sold, scrapped, given away or lost?")
        if data["how"] != "sold":
            data["amount"] = None
        elif data.get("amount") is None:
            return Ask("amount", f"How much did you get for {a.name}?")
        price = f" for {complaints.rupees(data['amount'])}" if data["amount"] not in (None, "?") else ""
        where = f"{a.place}, tag {a.tag}" if a.place else f"tag {a.tag}"
        return Ready(f"{a.name} ({where}) was {assets.HOW[data['how']]}{price}.{await self._cover(c, a.id)}"
                     " I will take it off your list and keep its history. Shall I do that?", data)

    @staticmethod
    async def _cover(c, asset: int) -> str:
        """A paper that still runs is worth a thought before it is forgotten."""
        today = await db.today(c)
        k = next((k for k in await cover.papers(c, asset) if k.ends >= today and k.covers_rest is not False), None)
        return f" Its {cover.KINDS[k.kind]} with {(await vendors.get(c, k.vendor)).name} still runs until {k.ends.day} {k.ends:%B %Y}." if k else ""

    async def read(self, c, me: Caller, data: dict, field: str, text: str) -> dict | None:
        if field == "asset":
            one = assets.pick(text, await assets.everything(c))
            return {**data, "asset": one.id} if one else None
        if field == "how":
            return {**data, "how": how_of(text)} if how_of(text) else None
        cost = "?" if assets.UNKNOWN.search(text) else complaints.cost_from(text)
        return {**data, "amount": cost} if cost is not None else None

    async def apply(self, c, me: Caller, data: dict) -> list[Outbound]:
        a = await assets.get(c, data["asset"])
        await assets.leave(c, me, a.id, data["how"], data["amount"] if data["amount"] != "?" else None)
        others = [m for m in await people.managers(c) if m.id != me.id]
        return [Outbound(me.address, f"Done. {a.name} is off your list. Its history is kept on the Assets page, under Retired."),
                *(Outbound(m.address, f"{me.name} took {a.name} off the list: {assets.HOW[data['how']]}.") for m in others)]
