"""Where Meta brings WhatsApp messages. Without its four settings it does not exist."""
import hmac
import json
import logging

from fastapi import APIRouter, HTTPException, Request, Response

from agentkit.channels import whatsapp
from agentkit.storage import outbox
from saathi.app.settings import settings
from saathi.modules import complaints

log = logging.getLogger("saathi")
router = APIRouter()
MOST = 1_000_000                 # bytes


def _on() -> None:
    if not settings().whatsapp:
        raise HTTPException(404)


@router.get("/whatsapp/webhook")
async def verify(request: Request) -> Response:
    _on()
    q = request.query_params
    if q.get("hub.mode") == "subscribe" and hmac.compare_digest(q.get("hub.verify_token", "").encode(), settings().whatsapp_verify.encode()):
        return Response(q.get("hub.challenge", ""), media_type="text/plain")
    raise HTTPException(403)


@router.post("/whatsapp/webhook")
async def came(request: Request) -> dict:
    """Keep the messages, then tell Meta we have them. They are answered by the workers."""
    _on()
    raw = bytearray()
    async for piece in request.stream():
        raw += piece
        if len(raw) > MOST:
            raise HTTPException(413)
    if not whatsapp.verified(bytes(raw), request.headers.get("x-hub-signature-256", ""), settings().whatsapp_secret):
        raise HTTPException(403)
    payload = json.loads(raw)
    for m in whatsapp.parse(payload, settings().whatsapp_number):
        if m.sender.split(":", 1)[1] not in settings().whatsapp_allowed:     # not kept, not answered
            log.warning("WhatsApp: a message from a number that is not approved was dropped")
            continue
        await request.app.state.talk.receive(m)
    for got in whatsapp.receipts(payload, settings().whatsapp_number):
        await outbox.became(got, complaints.not_told)
    return {"ok": True}
