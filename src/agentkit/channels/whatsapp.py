"""WhatsApp, through Meta's Graph API. Nothing outside this file knows what Meta sends.

A person must have written in the last 24 hours, else Meta refuses the message, and the manager is told to call.
"""
import hashlib
import hmac
import logging

import httpx

from agentkit.messages import Inbound, Outbound, Receipt

log = logging.getLogger("agentkit")
NAME = "whatsapp"
STATES = {"delivered": "delivered", "read": "read", "failed": "failed"}


def verified(raw: bytes, signature: str, secret: str) -> bool:
    """Did Meta send this? Checked on the bytes as they came, before anything reads them."""
    good = "sha256=" + hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
    return bool(secret) and hmac.compare_digest(good.encode(), signature.encode())


def _values(payload: dict, number: str) -> list[dict]:
    """Only what is about our own number: one Meta app may serve several."""
    values = [change.get("value", {}) for entry in payload.get("entry", []) for change in entry.get("changes", [])]
    return [v for v in values if v.get("metadata", {}).get("phone_number_id") == number]


def parse(payload: dict, number: str) -> list[Inbound]:
    return [_one(m) for v in _values(payload, number) for m in v.get("messages", []) if m.get("from") and m.get("id")]


def _one(m: dict) -> Inbound:
    kind, sender = m.get("type"), f"{NAME}:{m['from']}"
    if kind == "text":
        return Inbound(m["id"], sender, "text", m["text"]["body"][:4096])
    if kind == "audio":
        return Inbound(m["id"], sender, "voice", media=m["audio"].get("id"))
    if kind == "interactive" and "button_reply" in m["interactive"]:
        return Inbound(m["id"], sender, "tap", m["interactive"]["button_reply"]["id"])
    return Inbound(m["id"], sender, "other")


def receipts(payload: dict, number: str) -> list[Receipt]:
    """What became of messages we sent."""
    return [Receipt(STATES[s["status"]], s["id"], str(s["errors"][0].get("code")) if s.get("errors") else None)
            for v in _values(payload, number) for s in v.get("statuses", []) if s.get("status") in STATES and s.get("id")]


def body_for(message: Outbound) -> dict:
    body = {"messaging_product": "whatsapp", "to": message.to.split(":", 1)[1]}
    if not message.buttons or len(message.text) > 1024:      # too long for buttons: words always work
        return body | {"type": "text", "text": {"body": message.text[:4096]}}
    return body | {"type": "interactive", "interactive": {"type": "button", "body": {"text": message.text}, "action": {"buttons": [
        {"type": "reply", "reply": {"id": b.id, "title": b.title[:20]}} for b in message.buttons[:3]]}}}


class WhatsApp:
    def __init__(self, token: str, number: str, allowed: frozenset[str], transport: httpx.AsyncBaseTransport | None = None):
        self.allowed = allowed
        self.url = f"https://graph.facebook.com/v23.0/{number}/messages"
        self.http = httpx.AsyncClient(timeout=10, headers={"Authorization": f"Bearer {token}"}, transport=transport)

    async def send(self, message: Outbound, ref: str) -> Receipt:
        if message.to.split(":", 1)[1] not in self.allowed:
            return Receipt("failed", error="number not approved")
        try:
            r = await self.http.post(self.url, json=body_for(message))
        except (httpx.ConnectError, httpx.ConnectTimeout):       # it never left
            return Receipt("retry", error="unreachable")
        except httpx.HTTPError as e:                             # it may have gone
            return Receipt("unknown", error=type(e).__name__)
        try:
            got = r.json()
            if r.is_success:
                return Receipt("accepted", got["messages"][0]["id"])
            code = str(got["error"]["code"])
        except (ValueError, KeyError, IndexError, TypeError):
            if r.is_success:
                return Receipt("unknown", error="reply not understood")
            code = str(r.status_code)
        log.warning("WhatsApp refused a message: %s", code)
        return Receipt("retry" if r.status_code == 429 else "unknown" if r.status_code >= 500 else "failed", error=code)
