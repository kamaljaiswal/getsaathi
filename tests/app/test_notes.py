"""A voice note in the simulation goes the way of a typed message, and only from somebody in the visitor's own copy."""
import io
import re
import shutil
import subprocess
import wave
from pathlib import Path

import pytest
from test_web import heard, ready, site, visitor, work_off  # noqa: F401

from agentkit.sarvam.speech import Saaras, Unheard
from agentkit.storage import db
from saathi.app import notes
from saathi.app.main import app

WAV = {"content-type": "audio/wav"}


def sound(seconds=2.0, rate=16000, channels=1):
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(channels), w.setsampwidth(2), w.setframerate(rate)
        w.writeframes(b"\0\0" * int(seconds * rate) * channels)
    return out.getvalue()


@pytest.fixture
def ear(site):  # noqa: F811
    """Hears whatever is put in `said`."""
    notes._tried.clear()
    ear.said, ear.asked = "treadmill 3 is not starting", 0

    async def hears(raw):
        ear.asked += 1
        if ear.said is None:
            raise Unheard("no words")
        return ear.said

    async def begin():
        await ready()
        app.state.talk.ear = hears
    ear.begin = begin
    return ear


async def send(v, who="ravi", raw=None, headers=WAV):
    r = await v.post(f"/demo/voice-note?who={who}", content=sound() if raw is None else raw, headers=headers)
    await work_off()
    return r


def test_it_is_answered_like_typed_words_and_shown_as_heard(ear, run):
    async def work():
        await ear.begin()
        async with visitor() as v:
            await v.post("/demo/start", json={"place": "gym"})
            assert (await send(v)).json() == {"left": 39}
            mine = (await v.get("/demo/state")).json()["talk"][0]
            assert (mine["text"], mine["heard"], mine["photo"]) == ("treadmill 3 is not starting", True, None)
            assert "Shall I tell FitWorld?" in (await heard(v, "ravi"))[0]
            await v.post("/demo/send", json={"who": "ravi", "text": "yes"})
            await work_off()
            assert "needs a repair" in (await heard(v, "fitworld"))[0]
            assert [m["heard"] for m in (await v.get("/demo/state")).json()["talk"] if m["mine"]] == [True, False]
            ear.said = "sparks from treadmill 3"
            await send(v)
            assert any("stop using it" in m for m in await heard(v, "ravi"))
        async with db.tx() as c:
            assert (await db.one(c, "select count(*) as n from file"))["n"] == 0      # the sound is not kept
    run(work())


def test_what_is_no_voice_note(ear, run):
    async def work():
        await ear.begin()
        async with visitor() as v:
            assert (await send(v)).status_code == 401
            await v.post("/demo/start", json={"place": "gym"})
            assert (await send(v, headers={"content-type": "text/plain"})).status_code == 415
            assert (await send(v, who="anita")).status_code == 404
            assert (await send(v, raw=sound(40))).status_code == 413
            for bad in (b"", b"RIFF made up", sound(0.1), sound(rate=8000), sound(channels=2)):
                assert (await send(v, raw=bad)).status_code == 422
            assert ear.asked == 0                        # none of these cost anything
            ear.said = None
            got = await send(v)
            assert got.status_code == 422 and "could not hear" in got.json()["detail"]
            assert (await v.get("/demo/state")).json()["talk"] == []
    run(work())


def test_there_is_an_end_to_what_we_pay_for(ear, run, monkeypatch):
    monkeypatch.setattr(notes, "NOTES", 2)

    async def work():
        await ear.begin()
        ear.said = None                                  # also those that nobody could hear
        async with visitor() as v, visitor("10.0.0.2") as w:
            for one in (v, w):
                await one.post("/demo/start", json={"place": "gym"})
            assert [(await send(v)).status_code for _ in range(3)] == [422, 422, 429] and ear.asked == 2
            monkeypatch.setattr(notes, "NOTES_A_DAY", 2)
            assert (await send(w)).status_code == 429 and ear.asked == 2
    run(work())


def test_sarvam_is_told_what_kind_of_sound_it_is(run, monkeypatch):
    import httpx
    monkeypatch.setenv("SARVAM_API_KEY", "a stand-in")
    asked = []

    def server(request):
        asked.append(request.read())
        return httpx.Response(200, json={"transcript": "hello"})

    async def work():
        say = Saaras(httpx.MockTransport(server))
        assert [await say(sound()), await say(b"OggS made up")] == ["hello"] * 2
        assert b"audio/wav" in asked[0] and b"audio/ogg" in asked[1]
    run(work())


def test_the_page_never_writes_false():
    """"falseYes": a typed message is no voice note, and the page drew that "false" as a word."""
    script = (Path(__file__).parents[2] / "src/saathi/app/page/app.js").read_text()
    [draw] = re.findall(r"^(?:const el = .*?^};|function el\(.*?^})", script, re.S | re.M)
    page = "const document = { createElement: () => ({ kids: [], append(...k) { this.kids.push(...k); } }) };\n"
    ask = "\nconst got = el('div', { className: 'msg' }, false, null, undefined, 'Yes', 0).kids; process.stdout.write(JSON.stringify(got));"
    if not shutil.which("node"):
        pytest.skip("needs node")
    assert subprocess.run(["node", "-e", page + draw + ask], capture_output=True, text=True, check=True).stdout == '["Yes",0]'
