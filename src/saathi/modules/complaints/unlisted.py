"""A fault that belongs to nothing on record, or to one of several and nobody knows which. It is not lost, and nobody is asked twice."""
from agentkit import drafts
from agentkit.identity import Caller
from agentkit.messages import Outbound
from agentkit.module import Gone, Ready
from saathi.modules import assets, people
from saathi.modules.complaints import queries, rules

NO_THING = set("""here there hall room floor upstairs downstairs outside inside corner side place office machine device equipment something
everything all both other another which what who kuch kuchh sab yaavudo""".split())


def tidy(data: dict) -> str:
    return assets.planned(data["words"], [])[0]


def named(data: dict, everything: list) -> bool:
    """Did they name a thing that we do not have? Only a place, or "the machine", names none."""
    words, said = set(drafts.split(data.get("words", ""))), set(drafts.split(data.get("said", "")))
    if not assets.named(data.get("words", "")) or not words - NO_THING or assets.find("", everything, data.get("said", "")):
        return False
    return not data.get("said", "").isascii() or bool(words & said)      # a word of theirs, not a guess of the model


async def prepare(c, me: Caller, data: dict) -> Ready:
    name, tag = assets.planned(data["words"], await assets.everything(c, retired=True))
    problem = rules.tidy(data.get("problem", "")) or data.get("instead_of", {}).get("problem") or "not working"
    data = {**data, "do": "unlisted", "problem": problem}
    if data.get("by"):
        who = (await people.get(c, data["by"])).name
        return Ready(f"{who} reported a fault. {name}: {problem}. It is not on record yet. Shall I add it, with the ID {tag}, and note the fault?", data)
    if me.role == "manager":
        return Ready(f"{name}: {problem}. I do not have it on record yet. Shall I add it, with the ID {tag}, and note the fault?", data)
    return Ready(f"{name}: {problem}. I do not have it on record yet. Shall I tell {await people.who(c)}?", data)


async def unsure(c, me: Caller, data: dict, found: list) -> Ready | Gone:
    others = [m for m in await people.managers(c) if m.id != me.id]
    if me.role == "manager" or not others:
        return Gone("Okay. When you know which one it is, tell me its ID and what is wrong.")
    which = f"{', '.join(a.name for a in found[:-1])} or {found[-1].name}"
    problem = rules.tidy(data.get("problem", "")) or "not working"
    return Ready(f"Shall I tell {rules.names([m.name for m in others])} that one of them has a fault: {which}: {problem}?", {**data, "do": "unsure", "which": which, "problem": problem})


async def apply(c, me: Caller, data: dict, next_step) -> list[Outbound]:
    urgent = " It is urgent." if data.get("urgent") else ""
    if data["do"] == "unsure":
        line = f"{me.name} reported a fault, but does not know on which one: {data['which']}. The fault: {data['problem']}.{urgent} When you know, tell me its ID and what is wrong."
        others = [m for m in await people.managers(c) if m.id != me.id]
        return [Outbound(me.address, f"Done. I have told {rules.names([m.name for m in others])}."), *(Outbound(m.address, line) for m in others)]
    if me.role != "manager":
        out = [Outbound(me.address, f"Done. I have told {await people.who(c)}.")]
        for m in await people.managers(c):
            out += await drafts.ask(c, me, m, "complaints.report", {k: v for k, v in data.items() if k != "do"} | {"by": me.id, "source": me.turn})
        return out
    name, tag = assets.planned(data["words"], await assets.everything(c, retired=True))
    asset = await assets.add(c, me, data["words"], "", data.get("source"))
    asked = await people.get(c, data["by"]) if data.get("by") else None
    about = {"complaint": await queries.add(c, asked or me, data | {"asset": asset, "part": "", "vendor": None, "contract": None, "covered": False, "tell": False})}
    out = [Outbound(me.address, f"Done. I have added {name}, with the ID {tag}, and noted the fault. {await next_step(c, asset)}", about=about)]
    if asked and asked.address:
        out.append(Outbound(asked.address, f"{me.name} added {name}, with the ID {tag}. Your report is noted.", about=about))
    return out
