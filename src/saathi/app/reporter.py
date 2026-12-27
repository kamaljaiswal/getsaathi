"""Has the weekly reports made, behind the scenes. Our code counts, the managed agent writes, our code checks, and only then it is shown."""
import asyncio
import logging
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import httpx

from agentkit.identity import Caller
from agentkit.sarvam.managed import Managed
from agentkit.storage import db
from saathi.app.settings import settings
from saathi.app.web import PLACES
from saathi.modules import people, reports

ASK = "Please make the weekly report from the attached figures.json and brand.json. Follow the skill weekly-report."
TRIES = 3
LONG = timedelta(minutes=2)      # for one try. Most take half a minute, but now and then the agent falls silent
PAUSE = timedelta(seconds=30)    # after a try that did not even start
FROM = 6                         # on a Monday, from this hour
log = logging.getLogger("saathi")
agent = lambda: Managed(settings().report_agent)  # noqa: E731  a test puts another here


async def begin(c, me: Caller, by_itself: bool = False) -> int | None:
    """The seven days up to today, or on a Monday the week that has just ended. None: one is being made already."""
    last = await db.today(c) - timedelta(days=1 if by_itself else 0)
    look = await reports.look(c, me.tenant, PLACES / "photos")
    found = await reports.figures(c, me, last)
    return await reports.begin(c, me.tenant, last - timedelta(days=6), last, None if by_itself else me.id, found, {k: v for k, v in asdict(look).items() if k in ("name", "line", "colour", "logo")})


async def step() -> None:
    """Look at each report that is not done. Never waits for the agent."""
    async with db.tx() as c:
        found = await reports.to_do(c)
    for x in found:
        try:
            await _one(x["tenant"], x["id"])
        except Exception as e:                           # the next look goes on from what is kept
            log.warning("a report could not go on: %s", type(e).__name__)


async def _one(tenant: int, id: int) -> None:
    async with db.tx(tenant) as c:
        r = await reports.get(c, id)
        if r and r.state == "waiting":
            await reports.making(c, id)
    if r and r.state == "waiting":
        await _start(tenant, r)
    elif r and r.state == "making":
        await _follow(tenant, r)


async def _start(tenant: int, r) -> None:
    session = await agent().open()
    async with db.tx(tenant) as c:
        await reports.opened(c, r.id, session)
    turn = await agent().start(session, ASK, {"figures.json": r.figures, "brand.json": r.look})
    async with db.tx(tenant) as c:
        await reports.started(c, r.id, turn)


async def _follow(tenant: int, r) -> None:
    took, raw = datetime.now(timezone.utc) - r.since, None
    if not r.turn:
        if took < PAUSE:
            return
        bad = ["it did not start"]
    else:
        try:
            state = await agent().state(r.session, r.turn)
            if state == "completed":
                raw = await agent().made(r.session, reports.FILE)
        except httpx.HTTPError:
            state = "in_progress"                        # we could not ask. That says nothing about the report
        if state == "in_progress" and took < LONG:
            return
        bad = [f"the agent: {state}"] if state != "completed" else ["no file"] if not raw else await asyncio.to_thread(reports.wrong, raw, r.figures, r.look)
    async with db.tx(tenant) as c:
        if not bad:
            await reports.ready(c, r.id, raw)
        elif r.tries < TRIES:
            await reports.retry(c, r.id)
        else:
            await reports.failed(c, r.id)
        await db.log(c, None, "report", id=r.id, done=not bad, tries=r.tries, seconds=round(took.total_seconds()))
    if bad:
        log.warning("report %s, try %s: %s", r.id, r.tries, "; ".join(bad))
    if r.session:
        try:
            await agent().forget(r.session)              # nothing of it needs to stay there
        except httpx.HTTPError as e:
            log.warning("a session at Sarvam was not deleted: %s", type(e).__name__)


async def mondays(now: datetime | None = None) -> None:
    """For each real place that wants it: on Monday morning, the week that ended yesterday."""
    async with db.tx() as c:
        places = await db.rows(c, "select id, timezone from tenants() where visitor is null and not expired")
    for p in places:
        clock = now or datetime.now(ZoneInfo(p["timezone"]))
        if clock.weekday() or clock.hour < FROM:
            continue
        try:
            async with db.tx(p["id"]) as c:
                boss = next(iter(await people.managers(c)), None)
                if boss and await reports.weekly(c) and not await reports.until(c, await db.today(c) - timedelta(days=1)):
                    await begin(c, boss, by_itself=True)
        except Exception:                                # one place must not stop the others
            log.exception("the weekly report did not start for a place")
