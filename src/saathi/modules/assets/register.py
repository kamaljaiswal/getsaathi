"""Adding a new thing to look after. The agent hears what it is; code gives it a number and a tag, and a person agrees."""
import re

from agentkit import drafts
from agentkit.drafts import asking, split
from agentkit.identity import Caller
from agentkit.messages import Outbound
from agentkit.module import Ask, Gone, Ready
from agentkit.storage import db
from saathi.modules import people
from saathi.modules.assets import queries, rules
from saathi.modules.assets.rules import Asset

NO_NAME = set("a an the new one ones machine machines asset assets thing things item items it this that something equipment naya nayi hosa".split())
PAPER = set("warranty warrenty waranty guarantee amc card invoice bill receipt paper photo picture copy of is".split())     # what they send, not what it is for
NEWLY = set("new another more bought buy purchased arrived came naya nayi naye aaya aayi hosa hosadu bandide नया नयी नई आया आई ಹೊಸ ಬಂದಿದೆ".split())
PAPER_FOR = set("warranty warrenty waranty guarantee amc contract वारंटी गारंटी एएमसी ವಾರಂಟಿ ಎಎಂಸಿ".split())
NUMBERED = re.compile(r"^(.*?)\s*(\d+)$")
UNKNOWN = re.compile(r"\b(do\s?n.?t|do not|not) (know|sure)\b|\bno idea\b|\b(pata|maloom) nahi|\bgott?h?illa\b|पता नहीं|ಗೊತ್ತಿಲ್ಲ", re.IGNORECASE)
NOT_A_PLACE = re.compile(r"\b(request\w*|need\w*|want\w*|buy\w*|bought|order\w*|purchas\w*|budget|chahiye|kharid\w*|beku)\b", re.IGNORECASE)
LONG = 60                        # letters


class Register:
    """Data: name, place, in their words. by, source: a staff member asked for it."""
    name, roles = "assets.register", ("staff", "manager")
    grows = True                 # more details may come in any order

    async def prepare(self, c, me: Caller, data: dict) -> Ask | Ready | Gone:
        data = {**{k: v for k, v in data.get("instead_of", {}).items() if k in ("place", "by", "source")}, **data}
        if data.get("source") and await db.one(c, "select 1 as yes from asset where source = %s", data["source"]):
            return Gone(f"{tidy(data['name'])} is already added.")
        if not named(data.get("name", "")):
            return Ask("name", "You are adding a new asset. What is it called?")
        there = await queries.everything(c)
        name, tag = planned(data["name"], await queries.everything(c, retired=True))
        if not data.get("place"):
            return Ask("place", f"I do not have {name} on record yet, so I will add it first. Where is it kept?" if data.get("unlisted") else f"Where is {name} kept?")
        a = Asset(0, tag, name, tidy(data["place"]))
        twin = next((b for b in there if b.name.lower() == tidy(data["name"]).lower()), None)
        what = f"{rules.label(a, [a])}, with the tag {tag}."
        if twin:
            what += f" It is one more: you already have {rules.label(twin, there)}."
        if data.get("by"):
            return Ready(f"{(await people.get(c, data['by'])).name} asks me to add {what} Shall I add it?", data)
        ask = "Shall I add it?" if me.role == "manager" else f"Shall I ask {await people.who(c)} to add it?"
        return Ready(f"New: {what} {ask}", data)

    async def read(self, c, me: Caller, data: dict, field: str, text: str) -> dict | None:
        """Only a short, plain answer in English. Anything else goes to the agent, which puts it into English: records are kept in one language."""
        words = split(text)
        if me.language != "en" or asking(text) or UNKNOWN.search(text) or field == "place" and NOT_A_PLACE.search(text) or set(words) <= {"yes", "no"} or len(words) > (4 if field == "name" else 5):
            return None
        there = await queries.everything(c)
        if field == "place" and any(rules.names_another(text, Asset(0, "", "", ""), [a]) for a in there):
            return None                                  # about a machine we have, not about a place
        return {**data, field: tidy(text)}

    async def apply(self, c, me: Caller, data: dict) -> list[Outbound]:
        (name, tag), place = planned(data["name"], await queries.everything(c, retired=True)), tidy(data["place"])
        if me.role != "manager":
            return await people.ask_managers(c, me, self.name, data, name)
        await add(c, me, data["name"], place, data.get("source"))
        said = f"Added: {name}. Its tag is {tag}."
        if not await drafts.more(c, me):
            said += " Does it have a warranty or an AMC? Tell me with whom, and until when."
        out = [Outbound(me.address, said)]
        if data.get("by"):
            asked = await people.get(c, data["by"])
            out += [Outbound(asked.address, f"{me.name} approved it. {name} is added, with the tag {tag}. If it has a warranty or an AMC, tell me with whom, and until when.")] if asked.address else []
        return out

    async def lapsed(self, c, me: Caller, data: dict) -> list[Outbound]:
        return await people.say_lapsed(c, data, tidy(data.get("name", "")))

    async def refused(self, c, me: Caller, data: dict) -> list[Outbound]:
        return await people.say_refused(c, me, data, tidy(data.get("name", "")))


def planned(name: str, there: list[Asset]) -> tuple[str, str]:
    """The name and the tag that it would get."""
    return new_name(name, there), new_tag(name, there)


async def add(c, me: Caller, name: str, place: str, source: str | None = None) -> int:
    name, tag = planned(name, await queries.everything(c, retired=True))
    return (await db.one(c, "insert into asset (tenant, tag, name, place, source) values (%s, %s, %s, %s, %s) returning id",
                         me.tenant, tag, name, tidy(place), source))["id"]


def tidy(text: str) -> str:
    return " ".join(text.split()).strip(" .!,;:?\"'")[:LONG]


def named(name: str) -> bool:
    """Is it a name, and not only "a new machine"?"""
    return bool(set(split(name)) - NO_NAME - PAPER) and not tidy(name).isdigit()


def on_record(name: str, said: str, there: list[Asset]) -> list[Asset]:
    """They tell of a warranty or an AMC, and what the model wants to add is here already: which it may be. Empty if a new one has come."""
    words = set(split(said))
    return rules.find(name, there) if words & PAPER_FOR and not words & NEWLY else []


def new_name(name: str, there: list[Asset]) -> str:
    """As they say it. If we have one of that name, the next number."""
    name = tidy(name)
    name = name[0].upper() + name[1:]
    known = {a.name.lower() for a in there}
    if name.lower() not in known and not any(_base(a.name) == name.lower() for a in there):
        return name
    base = NUMBERED.sub(r"\1", name)
    used = [int(m[2]) for a in there if (m := NUMBERED.match(a.name)) and m[1].lower() == base.lower()]
    return f"{base} {max([1, *used]) + 1}"


def new_tag(name: str, there: list[Asset]) -> str:
    """The letters that its kind has already, or its first letters, and the next number."""
    base = _base(tidy(name))
    kin = next((m[1] for a in there if _base(a.name) == base and (m := NUMBERED.match(a.tag))), None)
    first = [w[0] for w in re.findall(r"[a-z]+", base)][:3]
    letters = kin or "".join(first).upper() or "A"
    used = [int(m[2]) for a in there if (m := NUMBERED.match(a.tag)) and m[1].upper() == letters.upper()]
    return f"{letters}{max([0, *used]) + 1}"


def _base(name: str) -> str:
    return NUMBERED.sub(r"\1", name).strip().lower()
