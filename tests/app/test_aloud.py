"""In the simulation, a reply in the visitor's own copy can be read aloud. No sound is asked of Sarvam here."""
import asyncio
import base64
import json

import httpx
import pytest
from test_web import ready, site, visitor, work_off  # noqa: F401
from tests_panel import H

from agentkit.sarvam.aloud import MOST, Bulbul, Unsaid, short
from saathi.app import aloud


@pytest.fixture
def mouth(site, monkeypatch):  # noqa: F811
    """Reads nothing: it notes what it was asked to read."""
    aloud._made.clear(), aloud._kept.clear()
    asked = []

    async def says(text, language):
        asked.append((text, language))
        return b"sound"
    monkeypatch.setattr(aloud, "voice", says)
    return asked


async def switch(v, on=True):
    await v.post("/demo/panel", json={}, headers=H)
    return await v.post("/api/voice-replies", json={"on": on}, headers=H)


async def replied(v, on=True) -> str:
    await v.post("/demo/start", json={"place": "gym"})
    if on:
        assert (await switch(v)).json() == {"on": True}
    await v.post("/demo/send", json={"who": "ravi", "text": "treadmill 3 is not starting"})
    await work_off()
    talk = (await v.get("/demo/state")).json()["talk"]
    assert [m["tapped"] for m in talk if m["mine"]] == [False]
    return next(m["id"] for m in talk if not m["mine"])


def test_a_reply_with_no_voice_for_its_language_is_marked():
    def mute(text, mine=False):
        return aloud.marked({"mine": mine, "text": text}).get("mute", False)

    assert mute("کیا میں بتا دوں؟") and mute("মই কোম্পানীক জনাম নে?\nৰবিবাৰ")       # Urdu, Assamese
    assert not mute("Shall I tell FitWorld?") and not mute("क्या मैं बता दूँ?") and not mute("کیا میں بتا دوں؟", mine=True)


def test_a_reply_is_read_once_and_only_to_its_own_copy(mouth, run):
    async def work():
        await ready()
        async with visitor() as v, visitor() as other:
            reply = await replied(v)
            got = await v.get(f"/demo/speech/{reply}")
            assert (got.status_code, got.content, got.headers["content-type"]) == (200, b"sound", "audio/mpeg")
            assert (await v.get(f"/demo/speech/{reply}")).content == b"sound" and len(mouth) == 1
            [(text, language)] = mouth
            assert language == "en" and "*" not in text and "Shall I tell FitWorld?" in text
            await other.post("/demo/start", json={"place": "gym"})
            await switch(other)
            for who, what in ((other, reply), (v, "out-999999"), (v, "in-1"), (v, "out-x")):
                assert (await who.get(f"/demo/speech/{what}")).status_code == 404
            assert len(mouth) == 1
    run(work())


def test_it_is_off_until_an_admin_switches_it_on(mouth, run):
    async def work():
        await ready()
        async with visitor() as v:
            reply = await replied(v, on=False)
            assert (await v.get("/demo/state")).json()["speak"] is False
            assert (await v.get(f"/demo/speech/{reply}")).status_code == 404 and mouth == []
            assert (await switch(v)).json() == {"on": True}
            assert (await v.get("/demo/state")).json()["speak"] is True
            assert (await v.get(f"/demo/speech/{reply}")).status_code == 200
            await switch(v, on=False)
            assert (await v.get(f"/demo/speech/{reply}")).status_code == 404     # even one already made
    run(work())


def test_an_open_page_sees_the_switch(mouth, run):
    """It asks only for what is new: the switch is news, though nobody wrote anything."""
    async def work():
        await ready()
        async with visitor() as v:
            await replied(v, on=False)
            await v.post("/demo/panel", json={}, headers=H)
            for on in (True, False):
                mark = (await v.get("/demo/state")).json()["mark"]
                assert (await v.get("/demo/state", params={"seen": mark})).json() == {"started": True, "same": True}
                await switch(v, on)
                assert (await v.get("/demo/state", params={"seen": mark})).json()["speak"] is on
    run(work())


def test_the_voice_reads_no_phone_number(mouth, run):
    his = "98" + "0" * 8

    async def work():
        await ready()
        async with visitor() as v:
            await replied(v)
            await v.post("/demo/send", json={"who": "ravi", "text": f"sparks from treadmill 3, I called {his}"})
            await work_off()
            [warned] = [m for m in (await v.get("/demo/state")).json()["talk"] if not m["mine"] and his in m["text"]]
            assert (await v.get(f"/demo/speech/{warned['id']}")).status_code == 200
            assert his not in mouth[-1][0] and "(a phone number)" in mouth[-1][0]
    run(work())


def test_a_copy_has_only_so_many(mouth, run, monkeypatch):
    monkeypatch.setattr(aloud, "HEARD", 0)

    async def work():
        await ready()
        async with visitor() as v:
            assert (await v.get(f"/demo/speech/{await replied(v)}")).status_code == 429 and mouth == []
    run(work())


@pytest.mark.parametrize("text, language", [
    ("Shall I tell FitWorld?", "en"), ("FitWorld ಗೆ ಹೇಳಲಾ?", "kn"), ("क्या मैं FitWorld को बता दूँ?", "hi"), ("मी FitWorld ला सांगू का? हे ठीक आहे", "mr"),
    ("آپ کب آئیں گے؟", None), ("তুমি কেতিয়া আহিবা? মই থকা", None)])
def test_the_language_is_told_by_its_letters(text, language):
    assert aloud.language(text) == language


def test_what_bulbul_is_asked(monkeypatch):
    monkeypatch.setenv("SARVAM_API_KEY", "test")
    seen = []

    def answer(request):
        seen.append(json.loads(request.content))
        return httpx.Response(200, json={"audios": [base64.b64encode(b"mp3").decode()]})

    async def work():
        assert await Bulbul(httpx.MockTransport(answer))("ನಮಸ್ಕಾರ", "kn") == b"mp3"
        assert (seen[0]["model"], seen[0]["language_code"], seen[0]["speaker"]) == ("bulbul:v4-flash", "kn-IN", "sahana_kn_customer")
        with pytest.raises(Unsaid):
            await Bulbul(httpx.MockTransport(lambda r: httpx.Response(500)))("hello", "en")
    asyncio.run(work())
    assert short("A. " * MOST).endswith(".") and len(short("A. " * MOST)) <= MOST
