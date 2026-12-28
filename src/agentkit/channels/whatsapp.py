"""WhatsApp, through Meta's Graph API. Nothing outside this file knows what Meta sends.

A person must have written in the last 24 hours, else Meta refuses the message, and the manager is told to call.
"""
import hashlib
import hmac
import logging
from urllib.parse import urlsplit

import httpx

from agentkit.messages import Inbound, Outbound, Receipt

log = logging.getLogger("agentkit")
NAME = "whatsapp"
GRAPH = "https://graph.facebook.com/v23.0"
METAS = (".fbsbx.com", ".facebook.com", ".whatsapp.net")      # only here does our key go
BIGGEST = 8_000_000              # bytes of a photo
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
    if kind in ("image", "document"):
        got = m[kind]
        photo = kind == "image" or got.get("mime_type", "").startswith("image/")
        return Inbound(m["id"], sender, "photo" if photo else "document", got.get("caption", "")[:1024], got.get("id"))
    if kind == "audio":
        return Inbound(m["id"], sender, "voice", media=m["audio"].get("id"))
    if kind == "contacts" and (card := _card(m["contacts"])):
        return Inbound(m["id"], sender, "text", card)
    if kind == "interactive" and "button_reply" in m["interactive"]:
        return Inbound(m["id"], sender, "tap", m["interactive"]["button_reply"]["id"])
    return Inbound(m["id"], sender, "other")


def _card(contacts: list[dict]) -> str:
    """A shared contact, as if they had typed it: "Name: phone number +..."."""
    lines = []
    for one in contacts:
        phones = [p.get("wa_id") or p.get("phone", "") for p in one.get("phones", [])]
        if phones and phones[0]:
            lines.append(f"{one.get('name', {}).get('formatted_name', '')[:80]}: phone number +{phones[0].lstrip('+')}")
    return "\n".join(lines)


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


def code_for(to: str, code: str, template: str, language: str) -> dict:
    """Meta's authentication template: the code goes in its text and in its copy button. Without a template, plain text."""
    body = {"messaging_product": "whatsapp", "to": to}
    if not template:
        return body | {"type": "text", "text": {"body": f"{code} is your sign-in code for Saathi. It works for 5 minutes. Do not share it."}}
    word = [{"type": "text", "text": code}]
    return body | {"type": "template", "template": {"name": template, "language": {"code": language}, "components": [
        {"type": "body", "parameters": word}, {"type": "button", "sub_type": "url", "index": "0", "parameters": word}]}}


class WhatsApp:
    def __init__(self, token: str, number: str, allowed: frozenset[str], transport: httpx.AsyncBaseTransport | None = None):
        self.allowed = allowed
        self.url, self.files = f"{GRAPH}/{number}/messages", f"{GRAPH}/{number}/media"
        self.http = httpx.AsyncClient(timeout=10, headers={"Authorization": f"Bearer {token}"}, transport=transport)

    async def send(self, message: Outbound, ref: str) -> Receipt:
        if message.to.split(":", 1)[1] not in self.allowed:
            return Receipt("failed", error="number not approved")
        return await self._post(body_for(message))

    async def send_code(self, address: str, code: str, template: str, language: str) -> Receipt:
        """Never goes through the outbox, which would keep it. If Meta refuses the template, plain text may still arrive."""
        to = address.split(":", 1)[1]
        if to not in self.allowed:
            return Receipt("failed", error="number not approved")
        got = await self._post(code_for(to, code, template, language))
        return await self._post(code_for(to, code, "", "")) if template and got.state == "failed" else got

    async def speak(self, to: str, sound: bytes) -> Receipt:
        """An MP3 as a voice message: Meta takes the file first, and then the message with its number. Never tried twice."""
        number = to.split(":", 1)[1]
        if number not in self.allowed:
            return Receipt("failed", error="number not approved")
        try:
            r = await self.http.post(self.files, data={"messaging_product": "whatsapp", "type": "audio/mpeg"}, files={"file": ("reply.mp3", sound, "audio/mpeg")})
            id = r.raise_for_status().json()["id"]
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as e:
            return Receipt("failed", error=type(e).__name__)
        return await self._post({"messaging_product": "whatsapp", "to": number, "type": "audio", "audio": {"id": id}})

    async def working(self, m: Inbound) -> None:
        """Blue ticks and "typing", until we answer or 25 seconds have passed. Only a courtesy: a failure changes nothing."""
        if m.sender.split(":", 1)[1] not in self.allowed:
            return
        try:
            r = await self.http.post(self.url, json={"messaging_product": "whatsapp", "status": "read", "message_id": m.id, "typing_indicator": {"type": "text"}})
            if not r.is_success:
                log.warning("WhatsApp showed no typing: %s", r.status_code)
        except httpx.HTTPError as e:
            log.warning("WhatsApp showed no typing: %s", type(e).__name__)

    async def media(self, id: str) -> bytes:
        """A photo that somebody sent. Meta gives an address for it that works for a few minutes."""
        if not id.isalnum():
            raise ValueError("not a media number")
        about = (await self.http.get(f"{GRAPH}/{id}")).raise_for_status().json()
        at = urlsplit(about["url"])
        if at.scheme != "https" or not (at.hostname or "").endswith(METAS):
            raise ValueError("not an address of Meta")
        raw = bytearray()
        async with self.http.stream("GET", about["url"]) as r:
            r.raise_for_status()
            async for piece in r.aiter_bytes():
                raw += piece
                if len(raw) > BIGGEST:
                    break                                # one byte too many is enough to be refused as too big
        return bytes(raw)

    async def _post(self, body: dict) -> Receipt:
        try:
            r = await self.http.post(self.url, json=body)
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
