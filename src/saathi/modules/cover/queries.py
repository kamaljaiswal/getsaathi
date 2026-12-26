"""The papers: warranties and AMCs."""
from datetime import date, timedelta

from agentkit.storage import db
from saathi.modules import assets, vendors
from saathi.modules.cover.rules import Contract, Decision, choose, lapsed

FIELDS = "id, asset, vendor, kind, starts, ends, parts, covers_rest, exclusions, file"


async def decide(c, asset: int, part: str | None, vendor: int | None = None) -> Decision:
    """Who should repair it. `vendor`: only their papers, once a person has chosen between two."""
    today = await db.today(c)
    found = await db.rows(c, f"select {FIELDS} from contract where asset = %s and ends >= %s and (starts is null or starts <= %s)",
                          asset, today, today)
    contracts = [Contract(**r) for r in found if vendor in (None, r["vendor"])]
    known = {v: await vendors.get(c, v) for v in {k.vendor for k in contracts}}
    d = choose(contracts, known, part or None, today)
    if d.answer != "none" or d.contract:
        return d
    all_ = [k for k in await papers(c, asset) if vendor in (None, k.vendor)]
    return lapsed(d, all_, {v: await vendors.get(c, v) for v in {k.vendor for k in all_}}, today)


async def papers(c, asset: int | None = None) -> list[Contract]:
    """All of them, or those of one thing, also the ended ones. The longest first."""
    return [Contract(**r) for r in await db.rows(c, f"select {FIELDS} from contract where %s::int is null or asset = %s order by ends desc, id",
                                                 asset, asset)]


async def ending(c, within: int) -> list[Contract]:
    """Those that end in the next `within` days, soonest first. Not those already renewed."""
    today = await db.today(c)
    here = {a.id for a in await assets.everything(c)}          # nobody renews the paper of a thing that has left
    return [Contract(**r) for r in await db.rows(c, f"""select {FIELDS} from contract k where ends between %s and %s
        and not exists (select 1 from contract newer where newer.asset = k.asset and newer.kind = k.kind
                        and newer.vendor = k.vendor and newer.ends > k.ends
                        and (newer.covers_rest is not false or k.covers_rest is false)) order by ends, id""",
                                                 today, today + timedelta(days=within)) if r["asset"] in here]


async def follows(c, k: Contract) -> date | None:
    """Until when another paper covers the whole thing after this one ends, if one does."""
    row = await db.one(c, "select max(ends) as ends from contract where asset = %s and id <> %s and ends > %s and covers_rest is not false", k.asset, k.id, k.ends)
    return row["ends"]
