"""The simulation: some hours pass at once. The real app looks after silent vendors by itself, every few minutes."""
import uuid

from fastapi import APIRouter, HTTPException, Request

from agentkit.storage import db, outbox
from saathi.app import web
from saathi.modules import complaints

router = APIRouter()
NOTHING = "No vendor owes a day just now, so nothing happens in these hours."


@router.post("/demo/later")
async def later(request: Request) -> dict:
    _, tenant = await web._tenant(request)
    if not tenant:
        raise HTTPException(401, web.ENDED)
    async with db.tx(tenant) as c:
        out = await complaints.chase(c, ahead=complaints.WAIT)
        await outbox.put(c, tenant, f"later:{uuid.uuid4().hex}", out)
    if not out:
        raise HTTPException(409, NOTHING)
    return {"hours": complaints.WAIT.seconds // 3600}
