"""Signing in to the panel. No number here is real, and no code leaves this computer."""
import asyncio
import json
import re

import httpx
import psycopg
import pytest

from agentkit import signin as kit
from agentkit.channels.whatsapp import WhatsApp
from agentkit.storage import db
from saathi.app import signin
from saathi.app.main import app
from saathi.app.settings import settings

SURESH, RAVI, FIRM, NOBODY, UNLISTED = (f"9100000000{n}" for n in ("01", "02", "03", "04", "05"))
H = {"X-Saathi": "1"}


@pytest.fixture
def phones(gym, monkeypatch):
    """The place with three phones. Gives the list of what Meta was sent."""
    for k, v in {"WHATSAPP_TOKEN": "t", "WHATSAPP_PHONE_NUMBER_ID": "n", "META_APP_SECRET": "s", "WHATSAPP_VERIFY_TOKEN": "v",
                 "WHATSAPP_ALLOWED": ",".join([SURESH, RAVI, FIRM, NOBODY]), "WHATSAPP_OTP_TEMPLATE": "code_please"}.items():
        monkeypatch.setenv(k, v)
    signin._tried.clear()
    sent = []

    def meta(request):
        sent.append(json.loads(request.content))
        return httpx.Response(200, json={"messages": [{"id": f"wamid.{len(sent)}"}]})
    app.state.whatsapp = WhatsApp("t", "n", settings().whatsapp_allowed, httpx.MockTransport(meta))
    with psycopg.connect(settings().owner_url) as c:
        c.execute("update person set address = 'whatsapp:' || %s where name = 'Suresh'", (SURESH,))
        c.execute("update person set address = 'whatsapp:' || %s where name = 'Ravi'", (RAVI,))
        c.execute("update vendor set address = 'whatsapp:' || %s where name = 'FitWorld'", (FIRM,))
    return sent


def browser(at="10.0.0.1"):
    return httpx.AsyncClient(transport=httpx.ASGITransport(app, client=(at, 1)), base_url="http://localhost", headers=H)


async def settle():
    while signin._going:
        await asyncio.gather(*signin._going)


async def code_for(b, sent, number):
    before = len(sent)
    r = await b.post("/api/signin/code", json={"number": number})
    await settle()
    assert r.status_code == 200, r.text
    return sent[-1]["template"]["components"][0]["parameters"][0]["text"] if len(sent) > before else None


async def enter(b, sent, number=SURESH):
    code = await code_for(b, sent, number)
    r = await b.post("/api/signin", json={"number": number, "code": code})
    await settle()
    return r


async def later(seconds):
    async with db.tx() as c:
        await c.execute("update login_code set created_at = created_at - make_interval(secs => %s)", (seconds,))


def test_a_code_opens_the_door_once(phones, run):
    async def work():
        async with browser() as b, browser() as other:
            assert (await b.get("/api/me")).status_code == 401
            code = await code_for(b, phones, f"+91 {SURESH[2:7]} {SURESH[7:]}")
            t = phones[0]["template"]
            assert re.fullmatch(r"\d{6}", code) and phones[0]["to"] == SURESH and t["name"] == "code_please"
            assert [p["parameters"][0]["text"] for p in t["components"]] == [code, code]
            r = await b.post("/api/signin", json={"number": SURESH, "code": f"{code[:3]} {code[3:]}"})
            cookie = r.headers["set-cookie"].lower()
            assert r.status_code == 200 and "httponly" in cookie and "samesite=lax" in cookie
            await settle()
            assert "new device" in phones[-1]["text"]["body"]
            assert (await b.get("/api/me")).json() == {"name": "Suresh", "rank": "owner", "place": "Pragati Gym", "brand": {"logo": "pragati-logo.svg", "colour": "#c2410c", "dark": "#1c1917"}, "simulation": False}
            assert (await other.post("/api/signin", json={"number": SURESH, "code": code})).status_code == 401      # used
            stolen = dict(b.cookies)
            assert (await b.post("/api/signout")).status_code == 200
            other.cookies.update(stolen)
            assert (await other.get("/api/me")).status_code == 401
    run(work())


def test_nobody_learns_which_numbers_we_know(phones, run):
    async def work():
        async with browser() as b:
            answers = [await b.post("/api/signin/code", json={"number": n}) for n in (SURESH, FIRM, NOBODY, UNLISTED)]
            await settle()
            assert {(r.status_code, r.text) for r in answers} == {(200, '{"ok":true}')}
            assert [m["to"] for m in phones] == [SURESH]                      # a vendor chats, and never signs in
            again = [await b.post("/api/signin/code", json={"number": n}) for n in (SURESH, NOBODY, UNLISTED)]
            assert {(r.status_code, r.text) for r in again} == {(again[0].status_code, again[0].text)} and again[0].status_code == 429
            wrong = [await b.post("/api/signin", json={"number": n, "code": "000000"}) for n in (NOBODY, UNLISTED)]
            assert {r.status_code for r in wrong} == {401}
        async with db.tx() as c:
            rows = await db.rows(c, "select row_to_json(l)::text as all from login_code l")
        assert len(rows) == 4 and not any(n[2:] in r["all"] for r in rows for n in (SURESH, UNLISTED))
    run(work())


def test_wrong_old_and_replaced_codes(phones, run):
    async def work():
        async with browser() as b:
            tries = lambda code: b.post("/api/signin", json={"number": SURESH, "code": code})  # noqa: E731
            code = await code_for(b, phones, SURESH)
            bad = "000000" if code != "000000" else "111111"
            assert {(await tries(bad)).status_code for _ in range(5)} == {401}
            assert (await tries(code)).status_code == 401                       # five wrong ones end it
            await later(40)
            old = await code_for(b, phones, SURESH)
            await later(40)
            new = await code_for(b, phones, SURESH)
            assert old == new or (await tries(old)).status_code == 401
            await later(301)
            assert (await tries(new)).status_code == 401
            for _ in range(2):
                await later(40)
                await code_for(b, phones, SURESH)
            await later(40)
            assert (await b.post("/api/signin/code", json={"number": SURESH})).status_code == 429     # five in an hour
    run(work())


def test_the_same_code_twice_at_once(phones, run):
    async def work():
        async with browser() as b, browser() as other:
            body = {"number": SURESH, "code": await code_for(b, phones, SURESH)}
            got = await asyncio.gather(b.post("/api/signin", json=body), other.post("/api/signin", json=body))
            await settle()
            assert sorted(r.status_code for r in got) == [200, 401]
    run(work())


def test_who_is_removed_is_out_at_once(phones, run, gym, monkeypatch):
    async def work():
        async with browser() as b, browser() as r:
            assert (await enter(b, phones)).status_code == (await enter(r, phones, RAVI)).status_code == 200
            assert (await r.get("/api/me")).json()["rank"] == "staff"
            async with db.tx(gym) as c:
                await c.execute("update person set active = false where name = 'Ravi'")
            assert (await r.get("/api/me")).status_code == 401
            monkeypatch.setenv("WHATSAPP_ALLOWED", RAVI)                        # taken off the list
            assert (await b.get("/api/me")).status_code == 401
    run(work())


def test_the_doors_limits(phones, run):
    async def work():
        async with browser() as b, browser("10.0.0.2") as far:
            assert (await b.post("/api/signin/code", json={"number": SURESH}, headers={"X-Saathi": ""})).status_code == 403
            assert (await b.post("/api/signin/code", json={"number": "12"})).status_code == 422
            seen = [(await b.post("/api/signin", json={"number": NOBODY, "code": "1"})).status_code for _ in range(signin.TRIES + 1)]
            assert seen[-1] == 429 and (await far.post("/api/signin", json={"number": NOBODY, "code": "1"})).status_code == 401
            app.state.whatsapp = None
            assert (await far.post("/api/signin/code", json={"number": SURESH})).status_code == 503
    run(work())


def test_a_refused_template_falls_back_to_text(phones, run):
    async def work():
        def meta(request):
            phones.append(json.loads(request.content))
            return httpx.Response(400, json={"error": {"code": 132001}}) if phones[-1]["type"] == "template" else httpx.Response(200, json={"messages": [{"id": "x"}]})
        w = WhatsApp("t", "n", settings().whatsapp_allowed, httpx.MockTransport(meta))
        assert (await w.send_code(f"whatsapp:{SURESH}", "000000", "gone", "en")).state == "accepted"
        assert [m["type"] for m in phones] == ["template", "text"]
        assert (await w.send_code(f"whatsapp:{UNLISTED}", "000000", "gone", "en")).state == "failed" and len(phones) == 2
    run(work())


def test_cleaning(phones, run):
    async def work():
        async with browser() as b:
            await enter(b, phones)
            await later(90000)
            await kit.clean()
            assert (await b.get("/api/me")).status_code == 200
        async with db.tx() as c:
            assert (await db.one(c, "select count(*) as n from login_code"))["n"] == 0
    run(work())
