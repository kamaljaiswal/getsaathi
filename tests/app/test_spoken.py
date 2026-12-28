"""Answers to voice notes that are also heard on WhatsApp. Meta and the voice are played here: nothing is sent, and no number is real."""
import asyncio
import json
import time

import httpx
import pytest
from test_whatsapp import OUR, SET, client, event, post

from agentkit import memory as kept
from agentkit.channels.whatsapp import WhatsApp
from agentkit.messages import Outbound
from agentkit.sarvam.aloud import Unsaid
from agentkit.sarvam.scripted import ScriptedChat, ScriptedRouter
from agentkit.storage import db, inbox, outbox
from saathi.app import aloud, morning, spoken, wiring
from saathi.app.main import app
from saathi.app.settings import settings

PHONES = {"ravi": "919100000001", "suresh": "919100000002", "fitworld": "919100000003"}
WHO = {number: name for name, number in PHONES.items()}
ASKED = "Treadmill 3: not starting."
HIS = "98" + "0" * 8             # shaped like a mobile number, and nobody's


class Road:
    """The whole way: Meta's signed message, our workers' steps, and what reaches Meta, in its order."""

    def __init__(self, tenant):
        self.tenant, self.got, self.read, self.files, self.n = tenant, [], [], [], 0
        self.fails, self.hears = "", "treadmill 3 is not starting"

    def meta(self, request):
        if request.method == "GET":
            return httpx.Response(200, json={"url": "https://lookaside.fbsbx.com/x"}) if "graph" in request.url.host else httpx.Response(200, content=b"ogg")
        if request.url.path.endswith("/media"):
            self.files.append(request.content)
            return httpx.Response(500) if self.fails == "file" else httpx.Response(200, json={"id": "77"})
        body = json.loads(request.content)
        if body.get("status") == "read":
            return httpx.Response(200, json={})
        if body["type"] == "audio" and self.fails == "audio":
            return httpx.Response(400, json={"error": {"code": 131053}})
        self.got.append((WHO[body["to"]], body["type"], body.get("audio") or (body["text"]["body"] if body["type"] == "text" else body["interactive"]["body"]["text"])))
        return httpx.Response(200, json={"messages": [{"id": f"wamid.{len(self.got)}"}]})

    async def open(self, on=True):
        async with db.tx(self.tenant) as c:
            for name in ("Ravi", "Suresh"):
                await c.execute("update person set address = %s where name = %s", (f"whatsapp:{PHONES[name.lower()]}", name))
            await c.execute("update vendor set address = %s, messages_ok_at = now() where name = 'FitWorld'", (f"whatsapp:{PHONES['fitworld']}",))
            await c.execute("insert into place_setting (tenant, voice_replies) values (%s, %s)", (self.tenant, on))
        self.phone = WhatsApp("t", OUR, frozenset(PHONES.values()), httpx.MockTransport(self.meta))
        self.app = await wiring.build(lambda: ScriptedChat(rules=[(r"not starting", ("complaints_report", {"machine": "treadmill 3", "problem": "not starting"})), (r".", "Okay.")]),
                                      ScriptedRouter([("starting", "service"), ("tuesday", "day")]))
        self.app.channels = {"whatsapp": self.phone}
        self.spoken = spoken.Spoken(self.app.channels)

        async def ear(sound):
            return self.hears
        self.app.ear = ear
        app.state.talk = self.app
        return self

    async def put(self, who, body="", kind="text"):
        """Only kept, as the webhook does it."""
        self.n += 1
        what = {"audio": {"audio": {"id": "77"}}, "text": {"text": {"body": body}},
                "tap": {"interactive": {"type": "button_reply", "button_reply": {"id": body, "title": "Yes"}}}}[kind]
        async with client() as c:
            m = {"id": f"in{self.n}", "from": PHONES[who], "type": "interactive" if kind == "tap" else kind} | what
            assert await post(c, event(m)) == 200

    async def answer(self):
        while await inbox.run_one(self.app.handle):
            pass
        while await outbox.send_one(self.app.channels, morning.lost, sent=self.spoken):
            pass

    async def heard(self):
        while self.spoken._jobs:
            await asyncio.gather(*self.spoken._jobs)

    async def say(self, who, body="", kind="text"):
        """Everything that reached Meta because of this."""
        before = len(self.got)
        await self.put(who, body, kind)
        await self.answer()
        await self.heard()
        return self.got[before:]

    async def states(self):
        async with db.tx(self.tenant) as c:
            return [r["state"] for r in await db.rows(c, "select state from outbound order by id")]


@pytest.fixture
def road(gym, monkeypatch):
    for k, v in (SET | {"WHATSAPP_ALLOWED": ",".join(PHONES.values())}).items():
        monkeypatch.setenv(k, v)
    r = Road(gym)

    async def voice(text, language):
        r.read.append((text, language))
        return b"ID3 sound"
    monkeypatch.setattr(aloud, "voice", voice)
    return r


def kinds(got, who="ravi"):
    return [kind for to, kind, _ in got if to == who]


def test_the_text_first_and_then_the_sound(road, run):
    async def work():
        await road.open()
        got = await road.say("ravi", kind="audio")
        assert kinds(got) == ["interactive", "audio"] and got[1][2] == {"id": "77"}       # the buttons stay
        [(text, language)] = road.read
        assert text.startswith(ASKED) and language == "en" and "*" not in text
        [file] = road.files
        assert b"ID3 sound" in file and b"audio/mpeg" in file and b"whatsapp" in file
    run(work())


def test_a_tap_after_a_voice_note_is_answered_aloud_and_nobody_else_is(road, run):
    async def work():
        await road.open()
        await road.say("ravi", kind="audio")
        async with db.tx(road.tenant) as c:
            d = await db.one(c, "select id, version from draft where state = 'open'")
        got = await road.say("ravi", f"yes:{d['id']}.{d['version']}", "tap")
        assert kinds(got) == ["text", "audio"] and kinds(got, "suresh") == kinds(got, "fitworld") == ["text"]
    run(work())


def test_who_types_gets_text_only(road, run):
    async def work():
        await road.open()
        await road.say("ravi", kind="audio")
        got = kinds(await road.say("ravi", "treadmill 3 is not starting"))      # also after an earlier voice note
        assert got and "audio" not in got
        assert len(road.read) == 1
    run(work())


def test_off_means_that_nothing_is_read(road, run):
    async def work():
        await road.open(on=False)
        assert kinds(await road.say("ravi", kind="audio")) == ["interactive"] and not road.read and not road.files
    run(work())


def test_a_vendor_who_speaks_is_answered_aloud(road, run):
    async def work():
        await road.open()
        for text in ("treadmill 3 is not starting", "yes"):
            await road.say("ravi", text)
        road.hears = "tuesday"
        assert kinds(await road.say("fitworld", kind="audio"), "fitworld") == ["interactive", "audio"]
    run(work())


@pytest.mark.parametrize("fails", ["voice", "surprise", "file", "audio"])
def test_the_text_stands_whatever_goes_wrong(road, run, monkeypatch, fails):
    """No try again, no news to the admin that something was lost, and the next answer is as good as ever."""
    async def broken(text, language):
        raise Unsaid("ReadTimeout") if fails == "voice" else RuntimeError("anything")

    async def work():
        await road.open()
        road.fails = fails
        if fails in ("voice", "surprise"):
            monkeypatch.setattr(aloud, "voice", broken)
        assert kinds(got := await road.say("ravi", kind="audio")) == ["interactive"] and len(got) == 1
        assert await road.states() == ["accepted"] and len(road.files) <= 1
        got = await road.say("ravi", "yes")
        assert kinds(got) == ["text"] and kinds(got, "fitworld") == ["text"] and set(await road.states()) == {"accepted"}
    run(work())


def test_a_slow_voice_holds_nobody_up(road, run, monkeypatch):
    """And its sound does not come after they have answered."""
    async def slow(text, language):
        road.read.append((text, language))
        await asyncio.sleep(1.5)
        return b"ID3 sound"

    async def work():
        monkeypatch.setattr(aloud, "voice", slow)
        await road.open()
        await road.put("ravi", kind="audio")
        began = time.monotonic()
        await road.answer()
        await asyncio.sleep(0.2)
        assert len(road.read) == 1 and kinds(road.got) == ["interactive"]
        await road.put("ravi", "yes")
        await road.answer()
        assert kinds(road.got) == ["interactive", "text"] and time.monotonic() - began < 1.4
        await road.heard()
        assert "audio" not in kinds(road.got) and not road.files
    run(work())


def test_a_voice_that_never_comes_is_given_up(road, run, monkeypatch):
    async def never(text, language):
        await asyncio.sleep(60)

    async def work():
        monkeypatch.setattr(aloud, "voice", never)
        monkeypatch.setattr(spoken, "WITHIN", 0.3)
        await road.open()
        assert kinds(await road.say("ravi", kind="audio")) == ["interactive"] and not road.spoken._jobs
        monkeypatch.setattr(spoken, "WITHIN", 60)
        await road.put("ravi", kind="audio")
        await road.answer()
        await asyncio.wait_for(road.spoken.stop(), 1)    # the app may stop at any time
        assert not road.spoken._jobs
    run(work())


def test_a_place_has_only_so_many_a_day(road, run, monkeypatch):
    async def work():
        monkeypatch.setattr(spoken, "A_DAY", 1)
        await road.open()
        assert "audio" in kinds(await road.say("ravi", kind="audio"))
        got = kinds(await road.say("ravi", kind="audio"))
        assert got and "audio" not in got and len(road.read) == 1
    run(work())


def test_a_language_without_a_voice_and_a_number(road, run):
    async def work():
        await road.open()
        await road.put("ravi", kind="audio")
        await inbox.run_one(road.app.handle)
        for text in ("کیا میں بتا دوں؟", f"FitWorld wrote: call {HIS}"):
            road.spoken(None, Outbound(f"whatsapp:{PHONES['ravi']}", text), "in1")
        await road.heard()
        assert road.read == [("FitWorld wrote: call (a phone number)", "en")]
    run(work())


def test_a_real_message_only_and_only_on_a_phone(road, run):
    """What we write by ourselves is not read aloud, nor what goes to a chat in the browser."""
    async def work():
        await road.open()
        await road.say("ravi", kind="audio")
        road.read.clear()
        road.spoken(road.tenant, Outbound(f"whatsapp:{PHONES['ravi']}", "FitWorld comes today."), "morning:1")
        road.spoken(road.tenant, Outbound("web:x:ravi", "Hello."), "in1")
        await road.heard()
        assert not road.read
    run(work())


def test_an_unapproved_number_is_never_spoken_to(road, run):
    async def work():
        await road.open()
        assert (await road.phone.speak("whatsapp:919100000009", b"x")).state == "failed" and not road.files
    run(work())


def test_news_about_a_sound_changes_nothing(road, run):
    """Meta tells of it like of any message. We keep no row for it."""
    async def work():
        await road.open()
        got = await road.say("ravi", kind="audio")
        async with client() as c:
            assert await post(c, event(statuses=[{"id": f"wamid.{len(got)}", "status": "failed", "errors": [{"code": 131053}]}])) == 200
        await road.answer()
        assert len(road.got) == len(got) and await road.states() == ["accepted"]
    run(work())


def test_something_broken_in_the_hook_leaves_the_message_sent(road, run):
    async def work():
        await road.open()

        def broken(*_):
            raise RuntimeError("anything")
        await road.put("ravi", kind="audio")
        await inbox.run_one(road.app.handle)
        assert await outbox.send_one(road.app.channels, sent=broken) and await road.states() == ["accepted"]
        assert not await outbox.send_one(road.app.channels, sent=broken) and len(road.got) == 1      # once
    run(work())


def test_with_the_real_workers(road, monkeypatch):
    """Joined as in the running app, and stopped while a sound is still being made."""
    kept.setup(settings().owner_url)

    async def work():
        async with wiring.running({}, lambda: ScriptedChat(rules=[]), ScriptedRouter([])):
            await road.open()
        chat = lambda: ScriptedChat(rules=[(r".", ("complaints_report", {"machine": "treadmill 3", "problem": "not starting"}))])  # noqa: E731
        async with wiring.running({"whatsapp": road.phone}, chat, ScriptedRouter([("starting", "service")])) as talk:
            app.state.talk, talk.ear = talk, road.app.ear
            await road.put("ravi", kind="audio")
            for _ in range(100):
                if "audio" in kinds(road.got):
                    break
                await asyncio.sleep(0.1)
        assert kinds(road.got) == ["interactive", "audio"]
    asyncio.run(work())
