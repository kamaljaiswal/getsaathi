"""Who is in the place, for the admin's People page. Read only: nobody is added or changed here."""
from fastapi import APIRouter, Depends, HTTPException, Response

from agentkit.storage import db
from saathi.app import tongues
from saathi.app.home import question
from saathi.app.signin import here
from saathi.modules import people, vendors

router = APIRouter()


def _reached(address: str | None) -> str:
    """Where we write to them. Never the whole number."""
    kind, _, rest = (address or "").partition(":")
    return f"WhatsApp, ending {rest[-4:]}" if kind == "whatsapp" else "Practice chat" if kind == "web" else "Not connected"


@router.get("/api/team")
async def team(response: Response, signed=Depends(here)) -> dict:
    who = signed[0]
    if who.role != "manager":
        raise HTTPException(403, "Only an admin can see the people.")
    response.headers["Cache-Control"] = "no-store"
    async with db.tx(who.tenant) as c:
        everyone = [(p, await people.member(c, p.id)) for p in await people.everyone(c)]
        return {"people": [{"id": p.id, "name": p.name, "rank": m.rank, "reached": _reached(p.address),
                            "language": tongues.NAMES.get(p.language, p.language)} for p, m in everyone],
                "vendors": [{"id": v.id, "name": v.name, "reached": _reached(v.address), "messages": v.messages_ok, "calls": v.calls_ok,
                             "language": tongues.NAMES.get(v.language, v.language)} for v in await vendors.everyone(c)],
                "question": await question(c, who)}
