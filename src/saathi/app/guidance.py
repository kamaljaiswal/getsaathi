"""The admin's guidance in the panel. Everyone signed in may read it; only an admin may change it."""
import asyncio
import time

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field

from agentkit.identity import Caller
from agentkit.storage import db
from saathi.app.home import question
from saathi.app.signin import here, ours
from saathi.modules import guidance

router = APIRouter(prefix="/api/guidance")
ANSWERS, DOCUMENTS = 50, 20      # for each place
BIGGEST, BIGGEST_TABLE = 2_000_000, 200_000      # bytes: a document, a CSV of answers
MADE_UP_PARTS, MADE_UP_A_DAY = 40, 1500     # passages embedded: of one document, and of all made-up places in a day
_embedded: list[tuple[float, int]] = []     # when and how many; one process serves the app


def _room_for_a_visitor(parts: int) -> bool:
    """It costs money, and anybody can make a made-up place."""
    _embedded[:] = [(t, n) for t, n in _embedded if time.monotonic() - t < 86400]
    if parts > MADE_UP_PARTS or sum(n for _, n in _embedded) + parts > MADE_UP_A_DAY:
        return False
    _embedded.append((time.monotonic(), parts))
    return True


class Written(BaseModel):
    question: str = Field(min_length=guidance.QUESTION[0], max_length=guidance.QUESTION[1])
    answer: str = Field(min_length=guidance.ANSWER[0], max_length=guidance.ANSWER[1])


def admin(signed=Depends(here)) -> Caller:
    if signed[0].role != "manager":
        raise HTTPException(403, "Only an admin can change the guidance.")
    return signed[0]


@router.get("")
async def everything(signed=Depends(here)) -> dict:
    async with db.tx(signed[0].tenant) as c:
        return {"answers": [vars(a) for a in await guidance.answers(c)], "question": await question(c, signed[0]),
                "documents": [{"id": d["id"], "title": d["title"], "parts": d["passages"], "added": f"{d['created_at']:%d %b %Y}"}
                              for d in await guidance.documents(c)]}


@router.get("/try")
async def try_a_question(q: str = Query(min_length=2, max_length=200), who: Caller = Depends(admin)) -> dict:
    """What a question would find, so an admin can check what they have written. No agent is asked."""
    close = await guidance.meaning.of_question(q)
    async with db.tx(who.tenant) as c:
        return {"answers": [vars(a) for a in await guidance.like(c, q)], "passages": await guidance.search(c, q, close)}


@router.post("/answers", dependencies=[Depends(ours)])
async def add_answer(given: Written, who: Caller = Depends(admin)) -> dict:
    question, answer = " ".join(given.question.split()), " ".join(given.answer.split())
    async with db.tx(who.tenant) as c:
        if len(await guidance.answers(c)) >= ANSWERS:
            raise HTTPException(409, f"There is room for {ANSWERS} answers. Please remove one first.")
        await guidance.add_answer(c, who.tenant, question, answer)
        await db.log(c, who, "guidance", added="answer")
    return {"told": ["Saved."]}


@router.post("/answers/csv", dependencies=[Depends(ours)])
async def add_answers(request: Request, name: str = Query(min_length=1, max_length=120), who: Caller = Depends(admin)) -> dict:
    """Many answers from one file. A question already there is left as it is."""
    raw = await _file(request, BIGGEST_TABLE, "200 KB")
    try:
        given = guidance.pairs(name, raw)
    except guidance.Unreadable as e:
        raise HTTPException(422, str(e)) from None
    async with db.tx(who.tenant) as c:
        there = {a.question.lower() for a in await guidance.answers(c)}
        new = [(q, a) for q, a in given if q.lower() not in there]
        if len(there) + len(new) > ANSWERS:
            raise HTTPException(409, f"There is room for {ANSWERS - len(there)} more answers, and this file has {len(new)} new ones. Nothing was added.")
        for question, answer in new:
            await guidance.add_answer(c, who.tenant, question, answer)
        if new:
            await db.log(c, who, "guidance", added="answers", count=len(new))
    skipped = len(given) - len(new)
    return {"told": [f"Added {len(new)} {'answer' if len(new) == 1 else 'answers'}." + (f" {skipped} already here." if skipped else "")]}


@router.post("/documents", dependencies=[Depends(ours)])
async def add_document(request: Request, name: str = Query(min_length=1, max_length=120), who: Caller = Depends(admin)) -> dict:
    """The file itself is the body. Only its text is kept."""
    raw = await _file(request, BIGGEST, "2 MB")
    try:
        parts = guidance.passages(await asyncio.to_thread(guidance.read, name, raw))
    except guidance.Unreadable as e:
        raise HTTPException(422, str(e)) from None
    title = " ".join(name.split())
    async with db.tx(who.tenant) as c:
        _room(await guidance.documents(c))
        made_up = (await db.one(c, "select visitor is not null as v from tenant where id = %s", who.tenant))["v"]
    meanings = None                              # asked for outside a transaction: it takes seconds
    if guidance.meaning.on() and (not made_up or _room_for_a_visitor(len(parts))):
        meanings = await guidance.meaning.of_passages(title, parts)
    async with db.tx(who.tenant) as c:
        _room(await guidance.documents(c))
        await guidance.add_document(c, who.tenant, title, parts, meanings)
        await db.log(c, who, "guidance", added="document", parts=len(parts))
    return {"told": [f"Added {name}." if meanings or not guidance.meaning.on() else f"Added {name}. For now it is found by its words only."]}


async def _file(request: Request, most: int, said: str) -> bytes:
    """The body as it arrives, stopped as soon as it is too big."""
    raw = bytearray()
    async for piece in request.stream():
        raw += piece
        if len(raw) > most:
            raise HTTPException(413, f"This file is too big. The limit is {said}.")
    return bytes(raw)


def _room(there: list) -> None:
    if len(there) >= DOCUMENTS:
        raise HTTPException(409, f"There is room for {DOCUMENTS} documents. Please remove one first.")


@router.post("/{what}/{id}/remove", dependencies=[Depends(ours)])
async def remove(what: str, id: int, who: Caller = Depends(admin)) -> dict:
    take = {"answers": guidance.remove_answer, "documents": guidance.remove_document}.get(what)
    async with db.tx(who.tenant) as c:
        if not take or not await take(c, id):
            raise HTTPException(404, "This one is not here.")
        await db.log(c, who, "guidance", removed=what)
    return {"told": ["Removed."]}
