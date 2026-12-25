"""The admin's guidance in the panel. Everyone signed in may read it; only an admin may change it."""
import asyncio

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field

from agentkit.identity import Caller
from agentkit.storage import db
from saathi.app.home import question
from saathi.app.signin import here, ours
from saathi.modules import guidance

router = APIRouter(prefix="/api/guidance")
ANSWERS, DOCUMENTS = 50, 20      # for each place
BIGGEST = 2_000_000


class Written(BaseModel):
    question: str = Field(min_length=3, max_length=200)
    answer: str = Field(min_length=2, max_length=600)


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
    """What a question would find, so an admin can check what they have written. No model is asked."""
    async with db.tx(who.tenant) as c:
        return {"answers": [vars(a) for a in await guidance.like(c, q)], "passages": await guidance.search(c, q)}


@router.post("/answers", dependencies=[Depends(ours)])
async def add_answer(given: Written, who: Caller = Depends(admin)) -> dict:
    question, answer = " ".join(given.question.split()), " ".join(given.answer.split())
    async with db.tx(who.tenant) as c:
        if len(await guidance.answers(c)) >= ANSWERS:
            raise HTTPException(409, f"There is room for {ANSWERS} answers. Please remove one first.")
        await guidance.add_answer(c, who.tenant, question, answer)
        await db.log(c, who, "guidance", added="answer")
    return {"told": ["Saved."]}


@router.post("/documents", dependencies=[Depends(ours)])
async def add_document(request: Request, name: str = Query(min_length=1, max_length=120), who: Caller = Depends(admin)) -> dict:
    """The file itself is the body. Only its text is kept."""
    raw = bytearray()
    async for piece in request.stream():
        raw += piece
        if len(raw) > BIGGEST:
            raise HTTPException(413, "This file is too big. The limit is 2 MB.")
    try:
        parts = guidance.passages(await asyncio.to_thread(guidance.read, name, bytes(raw)))
    except guidance.Unreadable as e:
        raise HTTPException(422, str(e)) from None
    async with db.tx(who.tenant) as c:
        if len(await guidance.documents(c)) >= DOCUMENTS:
            raise HTTPException(409, f"There is room for {DOCUMENTS} documents. Please remove one first.")
        await guidance.add_document(c, who.tenant, " ".join(name.split()), parts)
        await db.log(c, who, "guidance", added="document", parts=len(parts))
    return {"told": [f"Added {name}."]}


@router.post("/{what}/{id}/remove", dependencies=[Depends(ours)])
async def remove(what: str, id: int, who: Caller = Depends(admin)) -> dict:
    take = {"answers": guidance.remove_answer, "documents": guidance.remove_document}.get(what)
    async with db.tx(who.tenant) as c:
        if not take or not await take(c, id):
            raise HTTPException(404, "This one is not here.")
        await db.log(c, who, "guidance", removed=what)
    return {"told": ["Removed."]}
