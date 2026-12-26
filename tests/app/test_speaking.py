"""Everybody hears us in their own language and letters, and never a translation that lost something."""
import asyncio
import json

import httpx
import pytest

from agentkit.messages import Button, Outbound
from agentkit.sarvam import dates, translate
from agentkit.storage import db, inbox, outbox
from saathi.app import speaking
from saathi.app.speaking import Speaker, kept
from saathi.modules import complaints

from test_steps import talk

SAY = "Treadmill 3: noisy. It is under FitWorld's warranty until 27 June. Shall I tell FitWorld?"


@pytest.mark.parametrize("text, said, ok", [
    (SAY, "Treadmill 3: awaaz. Yeh 27 June tak FitWorld ki warranty mein hai. Kya main FitWorld ko bataun?", True),
    (SAY, "Treadmill 3: awaaz. Yeh 24 June tak FitWorld ki warranty mein hai.", False), (SAY, "Treadmill 3: awaaz, 27 June tak warranty.", False),
    ("Done. I have told Suresh.", "Done. Maine bata diya.", False), ("Which day can you come? Monday?", "Kab aayenge? Somvar?", True), ("Okay.", "", False)])
def test_what_must_survive(text, said, ok):
    assert kept(text, said) is ok


VISIT = "You will come on Tuesday, 29 December at 4 pm. Is that right?"


@pytest.mark.parametrize("text, said, sent", [       # what Mayura wrote, or nearly
    (VISIT, "Aap Mangalvar, 29 December ko shaam 4 baje aayenge. Kya ye sahi hai?", True),
    (VISIT, "Neevu Mangalavaara, 29 December, saayankaala 4 gantege bartteeri. Adu sari taane?", True),
    (VISIT, "Aap Somvaar, 29 December ko shaam 4 baje aayenge. Kya ye sahi hai?", False),        # Monday
    (VISIT, "Neevu Somavaara, 29 December, saayankaala 4 gantege bartteeri. Adu sari taane?", False),
    (VISIT, "ನೀವು ಸೋಮವಾರ, 29 ಡಿಸೆಂಬರ್, ಸಾಯಂಕಾಲ 4 ಗಂಟೆಗೆ ಬರ್ತೀರಿ. ಅದು ಸರಿ ತಾನೇ?", False),
    (VISIT, "Aap Mangalvar, 29 December ko subah 4 baje aayenge. Kya ye sahi hai?", False),      # in the morning
    (VISIT.replace("4 pm", "11 am"), "Aap Mangalvar, 29 December ko shaam 11 baje aayenge.", False),
    (VISIT.replace("4 pm", "12 pm"), "Aap Mangalvar, 29 December ko dopahar 12 baje aayenge.", True),
    ("I have heard you.", "Maine sun liya.", True)])        # "sun" is no Sunday
def test_a_day_that_changed_is_never_sent(gym, run, text, said, sent):
    async def mayura(*_):
        return said

    async def work():
        await language(gym, "FitWorld", "hi", False, "vendor")
        assert (await Speaker(mayura)(gym, Outbound("console:fitworld", text), False)).text == (said if sent else text)
    run(work())


def fake(log=None, fails=False, slow=0):
    async def translate(text, language, own_letters, names=()):
        if log is not None:
            log.append((text, language, own_letters))
        await asyncio.sleep(slow)
        if fails:
            raise RuntimeError
        return f"<{language}{'' if own_letters else '-en'}> {text}"
    return translate


async def language(tenant, who, code, own=True, table="person"):
    async with db.tx(tenant) as c:
        await c.execute(f"update {table} set language = %s, own_letters = %s where name = %s", (code, own, who))


@pytest.mark.parametrize("place, held", [("near the door", False), ("with Farhan", False), ("Block C", True), ("room 2", True), ("", False), (None, False)])
def test_which_places_are_names(place, held):
    assert speaking._is_a_name(place) is held


def test_a_place_in_plain_words_is_translated_and_a_tag_is_not(gym, run):
    """"यह near the door है", and CB2 written as सी.बी.2, which is on no label."""
    async def work():
        async with db.tx(gym) as c:
            await c.execute("update asset set place = 'Block C' where tag = 'W1'")
        near = await speaking._on_record(gym, "Treadmill 3: noisy. It is near the door. Shall I tell FitWorld?")
        assert near == {"Treadmill 3", "FitWorld"}
        assert await speaking._on_record(gym, "Exercise bike 2: noisy. It is at cardio corner. Its tag is CB2.") == {"Exercise bike 2", "CB2"}
        assert await speaking._on_record(gym, "Water purifier: leaking. It is at Block C.") == {"Water purifier", "Block C"}
        assert "T1" not in await speaking._on_record(gym, "The part is T10.")
    run(work())


def test_a_name_that_got_lost_is_tried_once_more_with_the_places_as_written(gym, run):
    ask, tries = "Which one: Treadmill 1 by the window, Treadmill 2 in the middle or Treadmill 3 near the door?", []

    async def mayura(text, language, own_letters, names):
        tries.append(names)
        return text if "near the door" in names else "कौन सा: खिड़की से Treadmill 1, बीच में या दरवाजे के पास Treadmill 2?"

    async def work():
        await language(gym, "Ravi", "hi")
        assert (await Speaker(mayura).words(gym, Outbound("console:ravi", ask), False)).text == ask
        assert len(tries) == 2 and "near the door" not in tries[0]
        await Speaker(mayura).words(gym, Outbound("console:ravi", "I have told FitWorld."), False)
        assert len(tries) == 4                               # lost both times: the English goes out
    run(work())


def test_each_in_their_own(gym, run):
    async def work():
        log = []
        speak, yes = Speaker(fake(log)), (Button("yes:1.1", "Yes"), Button("no:1.1", "No"))
        await language(gym, "Ravi", "kn", False)
        got = await speak(gym, Outbound("console:ravi", SAY, buttons=yes), False)
        assert got.text == f"<kn-en> {SAY}" and [b.title for b in got.buttons] == ["Haudu", "Beda"] and got.buttons[0].id == "yes:1.1"
        await language(gym, "FitWorld", "hi", True, "vendor")
        assert (await speak(gym, Outbound("console:fitworld", "Which day can you come?"), False)).text.startswith("<hi> ")
        await language(gym, "Ravi", "en")
        for same in (Outbound("console:ravi", SAY), Outbound("console:nobody", SAY), Outbound("console:fitworld", "haan", english=False)):
            assert await speak(gym, same, False) == same
        assert len(log) == 2
    run(work())


def test_words_of_others_are_not_translated(gym, run):
    async def work():
        log = []
        await language(gym, "Suresh", "hi")
        text = 'Ravi wrote: "burning smell, 2 days". Please check.'
        got = await Speaker(fake(log))(gym, Outbound("console:suresh", text), False)
        assert log[0][0] == "Ravi wrote: [0]. Please check." and got.text == f"<hi> {text}"
    run(work())


def test_a_failure_sends_the_english_and_a_warning_has_both(gym, run, monkeypatch):
    async def work():
        await language(gym, "Ravi", "kn")
        plain = Outbound("console:ravi", "Please stop using it.")
        assert await Speaker(fake(fails=True))(gym, plain, False) == plain
        assert (await Speaker(fake())(gym, plain, True)).text == "<kn> Please stop using it.\n\nPlease stop using it."
        monkeypatch.setattr(speaking, "SOON", 0.05)
        assert await Speaker(fake(slow=1))(gym, plain, True) == plain
    run(work())


def test_what_they_write_in_decides_and_the_row_keeps_both(gym, run):
    async def work():
        t = await talk()

        async def last():
            while await inbox.run_one(t.app.handle):
                pass
            while await outbox.send_one({"console": t}, None, Speaker(fake())):
                pass
            return next(m.text for m in reversed(t.sent) if m.to == "console:ravi")
        from agentkit.messages import Inbound
        for n, (words, start) in enumerate([("treadmill 3 kharab hai", "<hi-en>"), ("hello", "<hi-en>"), ("ಟ್ರೆಡ್‌ಮಿಲ್ kharab", "<kn>"), ("the treadmill is broken", "")]):
            await t.app.receive(Inbound(f"s{n}", "console:ravi", "text", words))
            said = await last()
            assert said.startswith(start) and (start or "<" not in said), (words, said)
        async with db.tx(gym) as c:
            row = await db.one(c, "select body from outbound where body ? 'said' order by id limit 1")
        assert "<" not in row["body"]["text"] and row["body"]["said"]["text"].startswith("<hi-en>")
    run(work())


def test_mayura_tries_again_when_busy_and_remembers(run, monkeypatch):
    asked = []

    def server(request):
        asked.append(request)
        return httpx.Response(429) if len(asked) == 1 else httpx.Response(200, json={"translated_text": "Theek hai."})
    monkeypatch.setenv("SARVAM_API_KEY", "a stand-in")
    monkeypatch.setattr(translate, "WAITS", (0, None))

    async def work():
        m = translate.Translator(httpx.MockTransport(server))
        assert [await m("Okay.", "hi", False) for _ in range(2)] == ["Theek hai."] * 2
        assert len(asked) == 2 and b'"output_script":"roman"' in asked[1].content.replace(b'": "', b'":"')
    run(work())


def test_the_languages_mayura_lacks_keep_names_as_written(run, monkeypatch):
    asked = []

    def server(request):
        asked.append(json.loads(request.content))
        return httpx.Response(200, json={"translated_text": asked[-1]["input"].replace("Tell", "بتاؤ")})
    monkeypatch.setenv("SARVAM_API_KEY", "a stand-in")

    async def work():
        say = translate.Translator(httpx.MockTransport(server))
        assert await say("Tell FitWorld", "ur", names=("FitWorld",)) == "بتاؤ FitWorld"
        await say("Tell FitWorld", "kn", names=("FitWorld",))
        await say("Tell FitWorld", "hi", names=("FitWorld",))             # formal: it would write the name in Hindi letters
        await say("Tell FitWorld", "hi", False, names=("FitWorld",))
        await say("Tell FitWorld", "ml", names=("FitWorld",))
        assert [(a["model"], a.get("mode"), a["input"]) for a in asked] == [
            ("sarvam-translate:v1", None, "Tell {0}"), ("mayura:v1", "classic-colloquial", "Tell FitWorld"),
            ("mayura:v1", "formal", "Tell {0}"), ("mayura:v1", "classic-colloquial", "Tell FitWorld"), ("mayura:v1", "modern-colloquial", "Tell FitWorld")]
        assert {a["numerals_format"] for a in asked} == {"international"}
    run(work())


@pytest.mark.parametrize("language, said, want", [       # what Mayura wrote
    ("bn", "আপনি Sunday, 27th December, বিকেল 4-টে আসবেন।", "আপনি রবিবার, 27 ডিসেম্বর, বিকেল 4-টে আসবেন।"),
    ("te", "Sunday, 27 December సాయంత్రం 4 గంటలకు వస్తారు.", "ఆదివారం, 27 డిసెంబర్ సాయంత్రం 4 గంటలకు వస్తారు."),
    ("te", "January 2 వరకు", "జనవరి 2 వరకు"), ("bn", "2nd January পর্যন্ত", "2 জানুয়ারি পর্যন্ত"), ("bn", "May I come?", "May I come?"), ("ur", "Sunday", "Sunday")])
def test_days_and_months_in_their_own_letters(language, said, want):
    assert dates.own(said, language) == want


def test_bengali_is_asked_for_in_whole_sentences(run, monkeypatch):
    monkeypatch.setenv("SARVAM_API_KEY", "a stand-in key")
    asked = []

    def mayura(request):
        asked.append(json.loads(request.content))
        return httpx.Response(200, json={"translated_text": "আপনি Sunday, 27th December, বিকেল 4-টে আসবেন।"})

    async def work():
        speak = translate.Translator(httpx.MockTransport(mayura))
        text = "You will come on Sunday, 27 December at 4 pm."
        said = await speak(text, "bn")
        assert said == await speak(text, "bn") == "আপনি রবিবার, 27 ডিসেম্বর, বিকেল 4-টে আসবেন।" and kept(text, said)
        await speak(text, "ta")
        assert [a["mode"] for a in asked] == ["classic-colloquial", "modern-colloquial"]
    run(work())


@pytest.mark.parametrize("said, wrong", [("আপনি রবিবার, 27 ডিসেম্বর, বিকেল 4-টে আসবেন।", False), ("আপনি সোমবার, 27 ডিসেম্বর, বিকেল 4-টে আসবেন।", True), ("আপনি রবিবার, 27 ডিসেম্বর, সকাল 4-টে আসবেন।", True),
                                         ("ఆదివారం, 27 డిసెంబర్ సాయంత్రం 4 గంటలకు", False), ("തിങ്കളാഴ്ച, 27 ഡിസംബർ വൈകുന്നേരം 4 മണിക്ക്", True)])
def test_a_wrong_day_is_seen_in_every_language(said, wrong):
    assert complaints.clash("You will come on Sunday, 27 December at 4 pm.", said) is wrong
