"""The call button of the simulation: the browser's microphone, through us, to the voice agent and back.

The key stays here. The browser never says who it is: we know from the visitor's copy and the chat they pressed
it in, and give the agent a signed pass instead. Each started minute costs money, so there are limits.
"""
import asyncio
import base64
import logging
from contextlib import suppress
from urllib.parse import urlparse

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from pydantic import SecretStr

from agentkit import passes
from agentkit.storage import db
from saathi.app import voice, web
from saathi.app.settings import settings

LONGEST = 185                    # seconds; the agent ends itself at 180
FOR_A_COPY = 3
A_DAY = 30                       # calls from all visitors
AT_ONCE = 2                      # the workspace carries four
BIGGEST = 64 * 1024              # one piece of sound from the browser
RATE = 16000
router = APIRouter()
log = logging.getLogger(__name__)
_used: dict[tuple, int] = {}     # (day,) and (day, tenant). One worker; a restart forgets, which costs little
_now = 0


@router.get("/demo/voice")
async def on() -> dict:
    return {"on": settings().web_calls}


async def connect(who: str, heard, said, ended):
    """The only place that knows Sarvam's SDK. heard(sound, rate), said(role, words), ended() are ours."""
    from sarvam_conv_ai_sdk import AsyncSamvaadAgent
    from sarvam_conv_ai_sdk.messages import InteractionConfig, ServerMsgType
    from sarvam_conv_ai_sdk.messages.types import InteractionType, UserIdentifierType

    async def audio(m):
        heard(base64.b64decode(m.audio_base64), m.sample_rate or RATE)

    async def words(m):
        said(str(m.role), m.content)

    async def event(e):
        if e.type == ServerMsgType.USER_INTERRUPT:
            heard(b"", 0)        # they spoke over the agent: stop playing
        elif e.type == ServerMsgType.INTERACTION_END:
            ended()

    cfg = settings()
    config = InteractionConfig(
        org_id=cfg.samvaad_org, workspace_id=cfg.samvaad_workspace, app_id=cfg.samvaad_app, version=cfg.samvaad_version,
        # the pass is sent as the identifier and as a variable, so either way of setting up the agent's lookup works.
        # It is new each time, so no call remembers another
        user_identifier=who, user_identifier_type=UserIdentifierType.CUSTOM,
        interaction_type=InteractionType.CALL, sample_rate=RATE, agent_variables={"user_number": who})
    agent = AsyncSamvaadAgent(api_key=SecretStr(cfg.samvaad_key), config=config,
                              audio_callback=audio, transcript_callback=words, event_callback=event)
    await agent.start()
    if not await agent.wait_for_connect(8):
        await agent.stop()
        raise ConnectionError("the voice service did not answer")
    return agent


async def _who(ws: WebSocket, name: str) -> dict | None:
    """The person or vendor of this visitor's own copy, or None."""
    visitor, tenant = await web._tenant(ws)
    if not tenant:
        return None
    async with db.tx(tenant) as c:
        found = next((p for p in await web._cast(c) if p["address"] == f"web:{visitor}:{name}"), None)
        if not found:
            return None
        table = "vendor" if found["role"] == "vendor" else "person"
        row = await db.one(c, f"select id from {table} where address = %s", found["address"])
    return {"t": tenant, "i": row["id"], "r": found["role"]}


def _room(tenant: int, day) -> str | None:
    """Why not now, or None and the call is counted."""
    if _now >= AT_ONCE:
        return "Others are on a call just now. Please try again in a minute."
    if _used.get((day,), 0) >= A_DAY:
        return "Calls are used up for today. Please write instead."
    if _used.get((day, tenant), 0) >= FOR_A_COPY:
        return f"This copy has used its {FOR_A_COPY} calls. You can still write."
    for key in [(day,), (day, tenant)]:
        _used[key] = _used.get(key, 0) + 1
    return None


@router.websocket("/demo/call")
async def call(ws: WebSocket, who: str = "") -> None:
    global _now
    if urlparse(ws.headers.get("origin", "")).netloc != ws.headers.get("host"):      # no other site may start a call
        return await ws.close(1008)
    await ws.accept()
    me = settings().web_calls and len(who) <= 40 and await _who(ws, who)
    async with db.tx() as c:
        day = (await db.one(c, "select current_date as d"))["d"]
    why = "Please start a place first." if not me else _room(me["t"], day)
    if why:
        await ws.send_json({"sorry": why})
        return await ws.close()
    _now += 1
    try:
        await _talk(ws, me)
    finally:
        _now -= 1


async def _talk(ws: WebSocket, me: dict) -> None:
    out: asyncio.Queue = asyncio.Queue()       # to the browser: sound as bytes, the rest as small messages
    token = passes.make(voice.pass_key(), voice.LIVES, **me)
    try:
        agent = await connect(f"web:{token}",
                              heard=lambda sound, rate: out.put_nowait((rate, sound)),
                              said=lambda role, words: out.put_nowait({"role": role, "text": words}),
                              ended=lambda: out.put_nowait(None))
    except Exception:
        log.exception("a call could not start")
        await ws.send_json({"sorry": "I could not connect the call. Please try again, or write."})
        return await ws.close()

    async def down():
        rate = 0
        while (item := await out.get()) is not None:
            if isinstance(item, dict):
                await ws.send_json(item)
            elif not item[1]:
                await ws.send_json({"stop": True})
            else:
                if item[0] != rate:
                    rate = item[0]
                    await ws.send_json({"rate": rate})
                await ws.send_bytes(item[1])

    async def up():
        while True:
            sound = await ws.receive_bytes()
            if len(sound) > BIGGEST or not agent.is_connected():
                return
            await agent.send_audio(sound)

    tasks = [asyncio.create_task(t) for t in (down(), up(), agent.wait_for_disconnect())]
    try:
        await ws.send_json({"ready": RATE})
        await asyncio.wait(tasks, timeout=LONGEST, return_when=asyncio.FIRST_COMPLETED)
    except (WebSocketDisconnect, RuntimeError):
        pass                                     # they hung up
    finally:
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        await agent.stop()
        with suppress(WebSocketDisconnect, RuntimeError):     # already closed by them
            await ws.close()
