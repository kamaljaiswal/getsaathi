"""Saving a warranty or an AMC. The agent hears it; code works out the days, asks what is missing, and a person agrees."""
import re
from datetime import date

from psycopg.types.json import Jsonb

from agentkit.drafts import asking, split
from agentkit.identity import Caller
from agentkit.messages import Outbound
from agentkit.module import Ask, Gone, Ready
from agentkit.storage import db
from saathi.modules import assets, people, vendors
from saathi.modules.cover import dates, paper, queries, rules

AMC = set("amc contract maintenance ಎಎಂಸಿ एएमसी".split())
WARRANTY = set("warranty guarantee guaranty waranty warrenty वारंटी गारंटी ವಾರಂಟಿ ಗ್ಯಾರಂಟಿ".split())
ALL = set("nothing none everything all full no sab kuch nahi ella yella पूरा सब ಎಲ್ಲಾ".split())
SMALL = set("the a an is are left out part parts except excluding and yes".split())
UNSURE = set("only just bas sirf matra covered covers cover included includes not".split())      # it may mean the opposite
SAME = set("same before earlier previous old wahi wohi pehle pahle ade hinde वही पहले ಅದೇ ಹಿಂದೆ".split())
WITH = re.compile(r"^(?:it is |its |it's )?(?:with|from|by)\s+|\s+(?:se|ke saath|jothe|inda)$", re.IGNORECASE)
MORE = ("kind", "vendor", "until", "since", "left_out", "by", "source", "file", "exclusions", "periods", "model", "serial")


class Record:
    """Data, in their words: thing, kind, vendor, until, since, left_out. asset: once we know which. by, source: staff asked for it.

    From a photo of the paper also: file, exclusions, periods (parts with a period of their own), and place and new, if the thing is new to us.
    """
    name, roles, thing = "cover.record", ("staff", "manager"), "thing"
    grows = True

    async def prepare(self, c, me: Caller, data: dict) -> Ask | Ready | Gone:
        data = {**{k: v for k, v in data.get("instead_of", {}).items() if k in MORE}, **data}
        if data.get("source") and await db.one(c, "select 1 as yes from contract where source = %s", data["source"]):
            return Gone(f"The {rules.KINDS[kind_of(data['kind'])]} with {data['vendor']} is already saved.")
        found, everything = await _things(c, data)
        photo, name = data.get("file"), ""
        if photo and data.get("thing") and (data.get("new") or not found):       # new to us: one yes for the thing and its paper
            name, tag = assets.planned(data["thing"], await assets.everything(c, retired=True))
            if not data.get("place"):
                return Ask("place", f"Where is {name} kept?" if data.get("new") else
                           f"The paper is for {data['thing']}, and I have none of that name. If it is new, where is it kept? If not, which one is it?")
        elif len(found) != 1:
            if photo and found:
                return Ask("asset", f"{assets.which(found)} Or is it a new one?")
            if data.get("thing") and not found:
                if me.role != "manager":
                    return Gone(f"I do not have {data['thing']} on record yet. Once it is added, please tell me about its warranty or AMC again.")
                return Ask("asset", f"I do not have {data['thing']} yet. For which one is it?")
            return Ask("asset", assets.which(found) if found else "For which one is this warranty or AMC?")
        asset, kind = None if name else found[0], kind_of(data.get("kind", ""))
        name = name or asset.name
        if not kind:
            return Ask("kind", f"Is it a warranty or an AMC, for {name}?")
        called = rules.KINDS[kind]
        today, there = await db.today(c), await vendors.everyone(c)
        had = [k for k in (await queries.papers(c, asset.id) if asset else []) if k.kind == kind]
        if had and (not data.get("vendor") or SAME & set(split(data["vendor"]))):
            data = {**data, "vendor": next(v.name for v in there if v.id == had[0].vendor)}      # renewed: they see it before the yes
        if not data.get("vendor") or SAME & set(split(data["vendor"])):
            return Ask("vendor", f"With whom is the {called} for {name}?")
        vendor = vendors.named(data["vendor"], there)
        now = [k for k in had if vendor and k.vendor == vendor.id and k.covers_rest is not False]
        after = now[0].ends if now and now[0].ends >= today else None
        if photo and not data.get("since") and not dates.named(data.get("until", ""), today):
            return Ask("since", f"I cannot see on the paper from when the {called} counts. When was it bought or signed?")
        starts, ends = dates.span(data.get("until", ""), data.get("since", ""), today, after)
        if not ends:
            return Ask("until", f"Until when is the {called}? A date, or how long, such as 1 year.")
        if photo and ends < today and not any(end >= today for _, end in paper.periods(data, starts)):
            return Gone(f"This paper says that the {called} ended on {rules.day(ends, None)}, so I have not saved it.")
        if ends < today and not photo:
            return Ask("until", f"{rules.day(ends, None)} is already over. Until when is the {called}?")
        if starts and starts > ends:
            return Ask("until", f"That would end before it starts. Until when is the {called}?")
        if not data.get("left_out"):
            return Ask("left_out", f"Is any part left out of the {called}?", no_is_answer=True)
        if data["left_out"] == "yes":
            return Ask("left_out", "Which part is left out?")
        if any(k.ends == ends for k in now):
            return Gone(f"{name} already has {vendor.name}'s {called} until {rules.day(ends, None)}.")
        out = parts(data["left_out"])
        covers = "everything" if not out else f"everything except {', '.join(out)}"
        since = f"from {rules.day(starts, None)} " if starts else ""
        says = f"{name}: {called} with {vendor.name if vendor else data['vendor']}, {since}until {rules.day(ends, None)}. "
        says += "What it covers is not known." if data["left_out"] == "?" else f"It covers {covers}."
        if photo:
            says = f"I read this on the paper. {says.removesuffix('It covers everything.').strip()}{paper.details(data, starts)}"
        if name and not asset:
            says += f" {name} is new here, so I will add it with the tag {tag}. Kept: {data['place']}."
        if after:
            says += f" It follows the one that ends on {rules.day(after, None)}."
        if not vendor:
            says += f" {data['vendor']} is new here, so I will add the name."
        data = {**data, "asset": asset and asset.id, "starts": starts and starts.isoformat(), "ends": ends.isoformat()}
        if data.get("by"):
            return Ready(f"{(await people.get(c, data['by'])).name} asks me to save this. {says} Shall I save it?", data)
        ask = "Shall I save it?" if me.role == "manager" else f"Shall I ask {await people.who(c)} to approve it?"
        return Ready(f"{says} {ask}", data)

    async def read(self, c, me: Caller, data: dict, field: str, text: str) -> dict | None:
        """Only what plainly answers the question. Anything else goes to the agent, which understands more."""
        if field == "asset":
            found, everything = await _things(c, data)
            if data.get("file") and paper.is_new(text) and data.get("thing"):
                return {**data, "new": True}
            one = assets.pick(text, found or everything)
            return {**data, "asset": one.id} if one else None
        if field == "place":
            one = next((a for a in await assets.everything(c) if {a.name.lower(), a.tag.lower()} & {assets.tidy(text).lower()}), None)
            if one:
                return {**data, "asset": one.id}
            if paper.is_new(text) and len(split(text)) <= 3:
                return {**data, "new": True}
            fits = me.language == "en" and assets.named(text) and not asking(text) and not assets.UNKNOWN.search(text) and text not in ("yes", "no") and len(split(text)) <= 5
            return {**data, "place": assets.tidy(text)} if fits else None
        if field == "left_out":
            out = "?" if assets.UNKNOWN.search(text) else text if text == "yes" else leaves_out(text)
            plain = out in ("?", "yes", "nothing") or me.language == "en"            # the agent puts other languages into English
            if vendors.named(text, await vendors.everyone(c)):
                return None                              # a company is no part
            return {**data, "left_out": out} if out and plain and len(split(text)) <= 6 and not asking(text) else None
        if asking(text) or assets.UNKNOWN.search(text):
            return None
        if field == "kind":
            return {**data, "kind": text} if kind_of(text) else None
        if field == "since":
            return {**data, "since": text} if dates.span("1 year", text, await db.today(c))[0] else None
        if field == "until":
            return {**data, "until": text} if dates.span(text, data.get("since", ""), await db.today(c))[1] else None
        known, name = vendors.named(text, await vendors.everyone(c)), WITH.sub("", " ".join(text.split()).strip(" .!,"))
        fits = 0 < len(split(name)) <= 3 and not kind_of(name) and not any(dates.span(name, "", await db.today(c))) and text not in ("yes", "no")
        return {**data, "vendor": known.name if known else name[:60]} if known or fits else None

    async def apply(self, c, me: Caller, data: dict) -> list[Outbound]:
        name = await _name(c, data)
        kind = kind_of(data["kind"])
        if me.role != "manager":
            return await people.ask_managers(c, me, self.name, data, f"the {rules.KINDS[kind]} for {name}")
        vendor = vendors.named(data["vendor"], await vendors.everyone(c)) or await vendors.add(c, me, data["vendor"])
        starts, ends = data["starts"] and date.fromisoformat(data["starts"]), date.fromisoformat(data["ends"])
        asset = data["asset"] or await assets.add(c, me, data["thing"], data["place"])
        await assets.plate(c, asset, data.get("model"), data.get("serial"))
        own = paper.periods(data, starts)
        told_of = {p: False for p in parts(data["left_out"])} | {p: end > ends for p, end in own}
        lines = [(starts, ends, told_of, None if data["left_out"] == "?" else True, data.get("exclusions"), data.get("source"))]
        lines += [(starts, end, {p: True}, False, None, None) for p, end in own]             # each part's own period
        for begins, until, covered, rest, left, source in lines:
            await c.execute("insert into contract (tenant, asset, vendor, kind, starts, ends, parts, covers_rest, exclusions, source, file)"
                            " values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                            (me.tenant, asset, vendor.id, kind, begins, until, Jsonb(covered), rest, left, source, data.get("file")))
        said = f"Saved: {name} has {vendor.name}'s {rules.KINDS[kind]} until {rules.day(ends, None)}."
        more = "" if vendor.messages_ok and vendor.address else f" I cannot write to {vendor.name} yet, so please call them when it breaks.{" If they agree to get messages, send me their number here." if me.role == "manager" else ""}"
        told = [Outbound(me.address, f"{said}{more}")]
        if data.get("by"):
            asked = await people.get(c, data["by"])
            told += [Outbound(asked.address, f"{me.name} approved it. {said}")] if asked.address else []
        return told

    async def lapsed(self, c, me: Caller, data: dict) -> list[Outbound]:
        return await people.say_lapsed(c, data, f"the {rules.KINDS[kind_of(data['kind'])]} for {await _name(c, data)}") if data.get("by") else []

    async def refused(self, c, me: Caller, data: dict) -> list[Outbound]:
        return await people.say_refused(c, me, data, f"the {rules.KINDS[kind_of(data['kind'])]} for {await _name(c, data)}") if data.get("by") else []


async def _name(c, data: dict) -> str:
    return (await assets.get(c, data["asset"])).name if data.get("asset") else assets.planned(data["thing"], await assets.everything(c, retired=True))[0]


async def _things(c, data: dict) -> tuple[list, list]:
    everything = await assets.everything(c)
    if data.get("asset"):
        return [a for a in everything if a.id == data["asset"]], everything
    return assets.find(data.get("thing", ""), everything), everything


def kind_of(text: str) -> str | None:
    words = set(split(text))
    amc, warranty = bool(words & AMC), bool(words & WARRANTY)
    return None if amc == warranty else "amc" if amc else "warranty"


def one_paper(a: dict, b: dict, today: date) -> bool:
    """Do these two, told in one message about one thing, tell of the same paper? Only if nothing that both say differs."""
    ends = lambda d: dates.span(d.get("until", ""), d.get("since", ""), today)[1]  # noqa: E731
    says = ((kind_of(d.get("kind", "")), d.get("vendor", "").replace(" ", "").lower(), ends(d), d.get("left_out", "").lower()) for d in (a, b))
    return all(not x or not y or x == y for x, y in zip(*says))


def leaves_out(text: str) -> str | None:
    """What these words say is left out: "nothing", or parts. None if they may mean something else, such as "only labour is covered"."""
    words = set(split(text)) - SMALL
    if words & UNSURE or not words:
        return None
    if words <= ALL:
        return None if words & set("all everything full sab ella पूरा सब ಎಲ್ಲಾ".split()) and "out" in split(text) else "nothing"
    return " ".join(text.split())[:80] if parts(text) else None


def parts(text: str) -> list[str]:
    """"the belt and the deck" names two. Nothing, or not known: none."""
    if text in ("?", "yes", "nothing"):
        return []
    named = [" ".join(w for w in split(p) if w not in SMALL) for p in re.split(r",|/|&|\band\b|\baur\b|\bmattu\b|और|ಮತ್ತು", text.lower())]
    return [p for p in dict.fromkeys(named) if p][:8]
