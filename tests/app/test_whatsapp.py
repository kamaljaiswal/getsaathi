"""WhatsApp without Meta: its messages are made here, and what we send is caught before it leaves. No number here is real."""
import asyncio
import hashlib
import hmac
import json

import httpx
import pytest

from agentkit.channels import whatsapp
from agentkit.messages import Button, Inbound, Outbound, Receipt
from agentkit.storage import db, inbox, outbox
from saathi.app import hearing
from saathi.app.main import app
from saathi.app.settings import settings

RAVI, OUR = "911111111111", "our-number-id"
SET = {"WHATSAPP_TOKEN": "t", "WHATSAPP_PHONE_NUMBER_ID": OUR, "META_APP_SECRET": "s", "WHATSAPP_VERIFY_TOKEN": "v",
       "WHATSAPP_ALLOWED": f"+{RAVI[:2]} {RAVI[2:]}, 12"}


def event(*messages, number=OUR, statuses=()):
    return {"entry": [{"changes": [{"value": {"metadata": {"phone_number_id": number}, "messages": list(messages), "statuses": list(statuses)}}]}]}


def text(id, body):
    return {"id": id, "from": RAVI, "type": "text", "text": {"body": body}}


@pytest.fixture
def on(gym, monkeypatch):
    for k, v in SET.items():
        monkeypatch.setenv(k, v)

    class Talk:
        receive = staticmethod(inbox.add)
    app.state.talk = Talk()
    return gym


def client():
    return httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://localhost")


async def post(c, payload, secret="s"):
    raw = json.dumps(payload).encode()
    return (await c.post("/whatsapp/webhook", content=raw, headers={
        "x-hub-signature-256": "sha256=" + hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()})).status_code


async def kept():
    async with db.tx() as c:
        return [r["payload"] for r in await db.rows(c, "select payload from inbound order by seq")]


def test_only_meta_gets_in(on, run):
    async def work():
        async with client() as c:
            good = {"hub.mode": "subscribe", "hub.verify_token": "v", "hub.challenge": "42"}
            assert (await c.get("/whatsapp/webhook", params=good)).text == "42"
            assert (await c.get("/whatsapp/webhook", params=good | {"hub.verify_token": "x"})).status_code == 403
            assert await post(c, event(text("a", "hi")), secret="wrong") == 403
            assert (await c.post("/whatsapp/webhook", content=b"x" * 1_000_001)).status_code == 413
            assert await post(c, event(text("a", "hi"), number="somebody-else")) == 200
            assert await kept() == []
    run(work())


def test_off_without_its_settings(on, run, monkeypatch):
    monkeypatch.delenv("META_APP_SECRET")

    async def work():
        async with client() as c:
            assert await post(c, event(text("a", "hi")), secret="") == 404
    run(work())


@pytest.mark.parametrize("allowed", ["", "910000000000", RAVI[:-1], "12"])
def test_only_approved_numbers(on, run, monkeypatch, allowed):
    """Empty means nobody. Meta still gets its 200, or it would keep sending."""
    monkeypatch.setenv("WHATSAPP_ALLOWED", allowed)
    asked = []

    async def work():
        async with client() as c:
            assert await post(c, event(text("a", "hi"))) == 200
        assert await kept() == []
        out = whatsapp.WhatsApp("t", OUR, settings().whatsapp_allowed, httpx.MockTransport(lambda r: asked.append(r)))
        assert (await out.send(Outbound(f"whatsapp:{RAVI}", "hello"), "1")).state == "failed" and not asked
    run(work())


def test_what_comes_in(on, run):
    async def work():
        tap = {"id": "b", "from": RAVI, "type": "interactive", "interactive": {"type": "button_reply", "button_reply": {"id": "yes:1.2", "title": "Yes"}}}
        async with client() as c:
            for _ in range(2):                           # Meta sends twice
                assert await post(c, event(text("a", "hi"), tap, {"id": "c", "from": RAVI, "type": "audio", "audio": {"id": "m1"}},
                                           {"id": "d", "from": RAVI, "type": "sticker"})) == 200
        assert [(m["kind"], m["text"], m["media"]) for m in await kept()] == [
            ("text", "hi", None), ("tap", "yes:1.2", None), ("voice", "", "m1"), ("other", "", None)]
        assert {m["sender"] for m in await kept()} == {f"whatsapp:{RAVI}"}
    run(work())


@pytest.mark.parametrize("status, body, state", [
    (200, {"messages": [{"id": "wamid.1"}]}, "accepted"), (200, {}, "unknown"), (429, {"error": {"code": 130429}}, "retry"),
    (400, {"error": {"code": 131047}}, "failed"), (500, {}, "unknown")])
def test_what_meta_answers(run, gym, status, body, state):
    asked = []

    def meta(request):
        asked.append(json.loads(request.content))
        return httpx.Response(status, json=body)

    async def work():
        out = whatsapp.WhatsApp("t", OUR, frozenset({RAVI}), httpx.MockTransport(meta))
        got = await out.send(Outbound(f"whatsapp:{RAVI}", "Shall I?", buttons=(Button("yes:1.0", "Yes"), Button("no:1.0", "No"))), "1")
        assert got.state == state and asked[0]["to"] == RAVI
        assert [b["reply"]["title"] for b in asked[0]["interactive"]["action"]["buttons"]] == ["Yes", "No"]
    run(work())


def test_news_about_a_sent_message(on, run):
    class Out:
        async def send(self, m, ref):
            return Receipt("accepted", "wamid.9")
    told = []

    async def lost(c, m, certain):
        told.append((m.to, certain))
        return []

    async def state():
        async with db.tx() as c:
            return (await db.one(c, "select state from outbound"))["state"]

    async def work():
        async with db.tx(on) as c:
            await outbox.put(c, on, "x", [Outbound(f"whatsapp:{RAVI}", "hello")])
        await outbox.send_one({"whatsapp": Out()})
        async with client() as c:
            for name in ("read", "delivered"):           # out of order
                assert await post(c, event(statuses=[{"id": "wamid.9", "status": name}])) == 200
            assert await state() == "read"
            assert await post(c, event(statuses=[{"id": "nobody", "status": "read"}])) == 200
        await outbox.became(Receipt("failed", "wamid.9"), lost)
        assert await state() == "read" and not told
        async with db.tx() as c:
            await c.execute("update outbound set state = 'accepted'")
        for _ in range(2):
            await outbox.became(Receipt("failed", "wamid.9", "131047"), lost)
        assert await state() == "failed" and told == [(f"whatsapp:{RAVI}", True)]
    run(work())


def test_connecting_a_place(gym, run):
    from pathlib import Path

    from saathi.app import connect, sample
    from saathi.modules import people, vendors
    place = {"people": [{"key": "suresh", "role": "manager"}, {"key": "ravi", "role": "staff"}], "vendors": [{"key": "fitworld"}]}
    for wrong in (["ravi=911111111111"], ["suresh=01111111"], ["suresh=+911111111111"], ["who=911111111111"],
                  ["suresh=911111111111", "ravi=911111111111"]):
        with pytest.raises(ValueError):
            connect.numbers(place, wrong)
    real = connect.numbers(place, ["suresh=911111111111"])
    tenant = sample.load(settings().owner_url, Path(connect.__file__).parents[3] / "sample" / "gym.yaml", real=real)

    async def work():
        assert (await people.at("whatsapp:911111111111")).name == "Suresh"
        async with db.tx(tenant) as c:
            assert all(v.address is None and not v.messages_ok for v in await vendors.everyone(c))
    run(work())


def test_they_see_that_we_are_writing(run):
    asked = []

    def meta(request):
        asked.append(json.loads(request.content))
        return httpx.Response(500 if len(asked) > 1 else 200, json={"success": True})

    async def work():
        out = whatsapp.WhatsApp("t", OUR, frozenset({RAVI}), httpx.MockTransport(meta))
        mine = Inbound("wamid.1", f"whatsapp:{RAVI}", "text", "hello")
        hearing.shows_work({"whatsapp": out}, mine, None)                    # a stranger
        hearing.shows_work({"web": object()}, Inbound("w", "web:x:ravi", "text", "hello"), True)
        hearing.shows_work({"whatsapp": out}, mine, True)
        await asyncio.sleep(0.05)
        await out.working(Inbound("wamid.2", "whatsapp:0000000000", "text", "hello"))         # not approved
        await out.working(mine)                                              # Meta fails: nothing happens
        assert asked == [{"messaging_product": "whatsapp", "status": "read", "message_id": "wamid.1", "typing_indicator": {"type": "text"}}] * 2
    run(work())


def test_photos_and_files_are_told_apart():
    got = whatsapp.parse(event({"id": "1", "from": RAVI, "type": "image", "image": {"id": "77", "mime_type": "image/jpeg", "caption": "card of T1"}},
                               {"id": "2", "from": RAVI, "type": "document", "document": {"id": "78", "mime_type": "image/png"}},
                               {"id": "3", "from": RAVI, "type": "document", "document": {"id": "79", "mime_type": "application/pdf"}}), OUR)
    assert [(m.kind, m.text, m.media) for m in got] == [("photo", "card of T1", "77"), ("photo", "", "78"), ("document", "", "79")]


@pytest.mark.parametrize("url, good", [("https://lookaside.fbsbx.com/x", True), ("https://example.com/x", False), ("http://lookaside.fbsbx.com/x", False),
                                       ("https://evilfbsbx.com/x", False)])
def test_our_key_goes_only_to_meta(run, url, good):
    asked = []

    def meta(request):
        asked.append(str(request.url))
        return httpx.Response(200, json={"url": url}) if "/77" in str(request.url) else httpx.Response(200, content=b"photo")

    async def work():
        w = whatsapp.WhatsApp("t", OUR, frozenset({RAVI}), httpx.MockTransport(meta))
        if good:
            assert await w.media("77") == b"photo"
        else:
            with pytest.raises(ValueError):
                await w.media("77")
            assert len(asked) == 1
    run(work())
