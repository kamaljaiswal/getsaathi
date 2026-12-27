"""A photo of a paper: fetch it, see whether it can be read, have it read, and open a draft. Nothing is saved before the person's yes."""
import asyncio
import logging

from agentkit import drafts, photos
from agentkit.identity import Caller
from agentkit.mcp import policy
from agentkit.messages import Inbound, Outbound
from agentkit.sarvam.documents import Busy, Unreadable
from agentkit.storage import db, files, outbox
from saathi.modules import assets, cover

A_DAY = 30                       # photos of one place that we read: each costs about a rupee
READING = "I am reading it. This takes a few seconds."
NO_PDF = "I can read photos, but not files yet. Please send a photo of the page."
NO_PHOTO = "I could not open this photo. Please send it again, as a normal photo."
BLURRED = "This photo is not sharp enough to read. Please hold the phone still, with good light, and send it again."
NOT_READ = "I could not read this one. Please send a clearer photo of the whole page, or tell me what it says."
BUSY = "I cannot read photos just now. Nothing is wrong with yours. Please send it again in a few minutes, or tell me what the paper says."
NO_PAPER = ("I see no warranty card or AMC paper in this photo. I cannot read a bill here: for something new, send its warranty card. "
            "If something needs repair, please tell me in words what is wrong.")
ENOUGH = "These are enough photos for today. Please tell me in words what the paper says."
log = logging.getLogger("saathi")


async def take(reader, channels: dict, me: Caller, m: Inbound) -> list[str]:
    """What to say, besides the question of the draft it opened."""
    if m.kind == "document":
        return [NO_PDF]
    async with db.tx(me.tenant) as c:
        kept = await files.of(c, m.id)
        if not kept and await files.lately(c) >= A_DAY:
            return [ENOUGH]
    if not kept:                                         # the web page brings the photo itself
        try:
            photo = await asyncio.to_thread(photos.clean, await channels[m.sender.split(":", 1)[0]].media(m.media or ""))
        except photos.NoPhoto:
            return [NO_PHOTO]
        async with db.tx(me.tenant) as c:
            await files.keep(c, me.tenant, m.id, photo)
            kept = await files.of(c, m.id)
    got = kept["fields"]
    if got is None and not kept["photo"]:
        return [NOT_READ]                                # emptied by an earlier try
    if got is None:
        if photos.sharpness(bytes(kept["photo"])) < photos.SHARP_ENOUGH:
            return await _of_no_use(me, kept["id"], BLURRED)
        try:
            got = await _read(reader, me, m, kept)
        except Unreadable as e:
            log.warning("a paper could not be read: %s", e)
            return await _of_no_use(me, kept["id"], NOT_READ)
        except Busy as e:                                # the photo stays in the chat: it was not at fault
            log.warning("a paper was not read, the service: %s", e)
            return [BUSY]
    data = cover.meaning(got, kept["id"])
    if not data:
        return await _of_no_use(me, kept["id"], NO_PAPER if (got or {}).get("kind") not in ("warranty", "amc") else NOT_READ)
    async with db.tx(me.tenant) as c:
        why_not = await _open(c, me, m, data)
    return [why_not] if why_not else []


async def _read(reader, me: Caller, m: Inbound, kept: dict) -> dict:
    """The job's number is kept before we wait, so a message handled again is not paid for twice."""
    job = kept["job"]
    if not job:
        async with db.tx(me.tenant) as c:
            await outbox.put(c, me.tenant, f"{m.id}:reading", [Outbound(me.address, READING)])
        job = await reader.send(bytes(kept["photo"]), cover.FIELDS)
        async with db.tx(me.tenant) as c:
            await files.reading(c, kept["id"], job)
    got = await reader.result(job)
    if (seen := policy.calls.get()) is not None:
        seen.append({"tool": "read_paper"})
    async with db.tx(me.tenant) as c:
        await files.was_read(c, kept["id"], got)
    return got


async def _of_no_use(me: Caller, file: int, why: str) -> list[str]:
    async with db.tx(me.tenant) as c:
        await files.empty(c, file)
    return [why]


async def _open(c, me: Caller, m: Inbound, data: dict) -> str | None:
    """The words under the photo say best what it is for. If we were just asking about a warranty, the paper answers that."""
    named = assets.find(m.text, await assets.everything(c)) if m.text.strip() else []
    if len(named) == 1:
        data = {**data, "asset": named[0].id}
    now = await drafts.current(c, me)
    if now and now.action == "cover.record" and now.turn != m.id and not now.data.get("file"):
        known = {"thing", "asset"} if (now.data.get("thing") or now.data.get("asset")) and not named else set()
        await drafts.fill(c, me, now.action, {k: v for k, v in data.items() if k not in known}, lambda was: not was.get("file"))
        return None
    if now and now.action == "assets.register" and not now.data.get("name"):      # asked what it is called: the paper says
        data = {**data, **{k: now.data[k] for k in ("place",) if now.data.get(k)}}
        await drafts.set_aside(c, me, now)
    gone = await drafts.start(c, me, "cover.record", data)
    await cover.is_renewed(c, me)
    return gone
