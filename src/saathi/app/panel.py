"""The admin panel's addresses. Its questions are the same drafts as in the chat, with the same checks and the same yes."""
import re
import uuid
from dataclasses import replace
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from agentkit import drafts
from agentkit.identity import Caller
from agentkit.messages import Inbound, Outbound
from agentkit.storage import db, files, outbox
from saathi.app import answers, web, words, upkeep
from saathi.app import assets, repairs
from saathi.app.home import home, question
from saathi.app.signin import here, open_for, ours
from saathi.modules import assets as things
from saathi.modules import complaints, cover, people

router = APIRouter()
router.include_router(upkeep.router)
FIRST = "Please answer the question that is open first."
NOT_READ = "I could not read that as an answer. Please try other words."
ACTIONS = {"close": "complaints.close", "remind": "complaints.nudge", "ask": "complaints.ask", "add": "assets.register", "cover": "cover.record", "retire": "retire.thing"}
FOR_ALL = ("add", "cover")          # staff may ask for these: a manager then approves
PICTURES = web.PLACES / "photos"


class Begin(BaseModel):
    do: Literal["close", "remind", "ask", "add", "cover", "retire"]
    complaint: int | None = None
    asset: int | None = None     # with "cover" and "retire". "add" needs neither


class Answer(BaseModel):
    version: int
    say: Literal["yes", "no", "words"]
    text: str = Field("", max_length=500)


def _fresh(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


@router.get("/api/me", dependencies=[Depends(_fresh)])
async def me(signed=Depends(here)) -> dict:
    who, member = signed
    async with db.tx(who.tenant) as c:
        place = await db.one(c, "select name, brand, visitor is not null as made_up from tenant where id = %s", who.tenant)
    return {"name": who.name, "rank": member.rank, "place": place["name"], "brand": place["brand"], "simulation": place["made_up"]}


@router.get("/api/home", dependencies=[Depends(_fresh)])
async def first_page(signed=Depends(here)) -> dict:
    async with db.tx(signed[0].tenant) as c:
        return await home(c, signed[0])


@router.get("/api/assets", dependencies=[Depends(_fresh)])
async def all_assets(signed=Depends(here)) -> dict:
    async with db.tx(signed[0].tenant) as c:
        return {"assets": await assets.everything(c, signed[0]), "retired": await assets.retired(c, signed[0]), "question": await question(c, signed[0])}


@router.post("/api/assets/{id}/back", dependencies=[Depends(ours)])
async def bring_back(id: int, signed=Depends(here)) -> dict:
    """It was retired by mistake, or it was found again."""
    who = signed[0]
    if who.role != "manager":
        raise HTTPException(403, "Only an admin can do this.")
    async with db.tx(who.tenant) as c:
        if not await things.back(c, id):
            raise HTTPException(409, "This one is on the list already.")
        await db.log(c, who, "asset", back=id)
    return {"told": ["It is back on the list."]}


@router.get("/api/assets/{id}", dependencies=[Depends(_fresh)])
async def one_asset(id: int, signed=Depends(here)) -> dict:
    async with db.tx(signed[0].tenant) as c:
        found = await assets.one(c, signed[0], id)
        if not found:
            raise HTTPException(404, "This one is not here.")
        return found | {"question": await question(c, signed[0])}


@router.get("/api/files/{id}")
async def photo(id: int, signed=Depends(here)) -> Response:
    """The photo of a paper that is on record in this place."""
    async with db.tx(signed[0].tenant) as c:
        paper = any(k.file == id for k in await cover.papers(c))
        bill = signed[0].role == "manager" and any(b["invoice_file"] == id for b in (await things.all_bought(c)).values())     # bills: admins only
        kept = await files.photo(c, id) if paper or bill else None
    if not kept:
        raise HTTPException(404, "This photo is not here.")
    return Response(kept, media_type="application/pdf" if kept.startswith(b"%PDF-") else "image/jpeg", headers=web.PRIVATE)


@router.get("/api/pictures/{name}")
async def picture(name: str) -> Response:
    """A sample picture, the same for everybody. A place's own photos and bills are under /api/files."""
    if not re.fullmatch(r"[a-z0-9-]+\.(jpg|svg)", name) or not (PICTURES / name).is_file():
        raise HTTPException(404)
    return FileResponse(PICTURES / name, headers={"Content-Security-Policy": "default-src 'none'", "X-Content-Type-Options": "nosniff"})


@router.get("/api/repairs", dependencies=[Depends(_fresh)])
async def all_repairs(signed=Depends(here)) -> dict:
    async with db.tx(signed[0].tenant) as c:
        return await repairs.everything(c, signed[0]) | {"question": await question(c, signed[0])}


@router.post("/api/questions", dependencies=[Depends(ours)])
async def begin(wanted: Begin, signed=Depends(here)) -> dict:
    """A button of the panel. It only opens the question: nothing is saved or sent before the yes."""
    who = replace(signed[0], turn=f"panel-{uuid.uuid4().hex}")
    if who.role != "manager" and wanted.do not in FOR_ALL:
        raise HTTPException(403, "Only a manager can do this.")
    async with db.tx(who.tenant) as c:
        data = await _about(c, who, wanted)
        await outbox.put(c, who.tenant, f"{who.turn}:old", [o for o in await drafts.expire(c, who) if o.to != who.address])
        if await drafts.current(c, who):
            raise HTTPException(409, FIRST)
        why = await drafts.start(c, who, ACTIONS[wanted.do], data)
        now = await question(c, who)
        if not now:                                      # it was closed at once: nothing is left to do
            raise HTTPException(409, why or "That has changed meanwhile. Please look again.")
        return {"question": now, "told": []}


async def _about(c, who: Caller, wanted: Begin) -> dict:
    """What the new question is about, from this place only."""
    if wanted.do == "add":
        return {}
    if wanted.do in ("cover", "retire"):
        if not any(a.id == wanted.asset for a in await things.everything(c)):
            raise HTTPException(404, "This one is not here.")
        return {"asset": wanted.asset}
    found = next((x for x in await complaints.recent(c, who, 1000) if x.id == wanted.complaint), None)
    if not found:
        raise HTTPException(404, "That repair is not here.")
    if wanted.do == "ask":
        return {"asset": found.asset, "complaint": found.id}
    return {"complaint": found.id, "as": complaints.stamp(found), "said": ""}


@router.post("/api/questions/{id}", dependencies=[Depends(ours)])
async def reply(id: int, given: Answer, request: Request, signed=Depends(here)) -> dict:
    who = replace(signed[0], turn=f"panel-{uuid.uuid4().hex}", said=given.text, language="en")     # the panel is in English
    text = given.text.strip()
    if given.say == "words" and not text:
        raise HTTPException(422, "Please write something.")
    if given.say == "words" and words.danger(text):
        await request.app.state.talk.warn(who, Inbound(who.turn, who.address, "text", text))
    async with db.tx(who.tenant) as c:
        draft = await drafts.current(c, who)
        out = await _settle(c, who, draft, id, given, text)
        await outbox.put(c, who.tenant, who.turn, [o for o in out if o.to != who.address])
        asked = await question(c, who)
    return {"question": asked, "told": [o.text for o in out if o.to == who.address and not (asked and o.text == asked["text"])]}


async def _settle(c, who: Caller, draft: drafts.Draft | None, id: int, given: Answer, text: str) -> list[Outbound]:
    """What this answer does. A button counts only for the question it stood under."""
    if given.say == "words" and draft and (draft.id, draft.version) == (id, given.version):
        if words.stops(text):
            return await drafts.drop(c, who, draft)
        if words.is_yes(text) or words.is_no(text):
            given = given.model_copy(update={"say": "yes" if words.is_yes(text) else "no"})
        else:
            out = await drafts.answer(c, who, draft, text)
            return [Outbound(who.address, NOT_READ)] if out is None else out
    elif given.say == "words":
        return [Outbound(who.address, answers.STALE)]
    return await answers.settle(c, who, Inbound(who.turn, who.address, "tap", f"{given.say}:{id}.{given.version}"), draft) or []


@router.post("/demo/panel", dependencies=[Depends(ours)])
async def try_it(request: Request, response: Response) -> dict:
    """A visitor of the simulation opens the panel as the manager of their own made-up copy."""
    tenant = (await web._tenant(request))[1]
    if not tenant:
        raise HTTPException(401, "Please start a place first.")
    async with db.tx(tenant) as c:
        manager = (await people.managers(c))[0]
    await open_for(manager, request, response)
    return {"ok": True}
