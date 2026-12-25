"""Voice notes, and the Indian languages."""
import asyncio

import httpx
import pytest

from agentkit.sarvam.speech import Saaras, Unheard
from saathi.app import steps, tongues, words
from saathi.app.phrases import NOT_HEARD
from saathi.modules import people

from test_steps import saved, talk


class Phone:
    async def media(self, id):
        return b"OggS made up"


async def spoken(said):
    t = await talk()
    t.app.channels = {"console": Phone()}

    async def ear(sound):
        if isinstance(said, Exception):
            raise said
        return said
    t.app.ear = ear
    return t


def test_a_voice_note_is_handled_like_typed_words(gym, run):
    async def work():
        t = await spoken("T3 is not starting")
        assert "Treadmill 3" in (await t.say("", kind="voice"))[-1]
        await t.say("yes")
        assert len(await saved(gym)) == 1
    run(work())


def test_danger_in_a_voice_note_is_warned_of(gym, run):
    async def work():
        t = await spoken("sparks from T3")
        assert (await t.say("", kind="voice"))[0] == steps.WARNING
    run(work())


def test_a_voice_note_we_cannot_hear_is_said_so(gym, run):
    async def work():
        t = await spoken(Unheard("too long"))
        assert await t.say("", kind="voice") == [NOT_HEARD]
    run(work())


def test_a_strangers_voice_is_not_sent_anywhere(gym, run):
    async def work():
        t = await spoken(RuntimeError("it must not be heard"))
        assert await t.say("", who="nobody", kind="voice") == [steps.STRANGER]
    run(work())


def test_saaras_is_asked_and_its_words_taken(monkeypatch):
    monkeypatch.setenv("SARVAM_API_KEY", "a stand-in")

    async def work():
        ear = Saaras(httpx.MockTransport(lambda r: httpx.Response(200, json={"transcript": " T3  is torn "})))
        assert await ear(b"x") == "T3 is torn"
        for bad in (httpx.Response(400), httpx.Response(200, json={"transcript": ""}), httpx.Response(200, json={})):
            with pytest.raises(Unheard):
                await Saaras(httpx.MockTransport(lambda r: bad))(b"x")
    asyncio.run(work())


@pytest.mark.parametrize("code, text, yes, no, danger", [
    ("ta", "இயந்திரம் வேலை செய்யவில்லை", "ஆமாம்", "வேண்டாம்", "புகை வருகிறது"),
    ("te", "యంత్రం పని చేయడం లేదు", "అవును", "వద్దు", "పొగ వస్తోంది"),
    ("bn", "মেশিন চালু হচ্ছে না", "হ্যাঁ", "না", "ধোঁয়া বের হচ্ছে"),
    ("gu", "મશીન ચાલુ થતું નથી", "હા", "ના", "ધુમાડો નીકળે છે"),
    ("ml", "മെഷീൻ പ്രവർത്തിക്കുന്നില്ല", "അതെ", "വേണ്ട", "പുക വരുന്നു"),
    ("mr", "मशीन चालू होत नाही", "होय", "नको", "धूर येत आहे"),
    ("pa", "ਮਸ਼ੀਨ ਨਹੀਂ ਚੱਲ ਰਹੀ", "ਹਾਂ", "ਨਹੀਂ", "ਅੱਗ ਲੱਗ ਗਈ"),
    ("od", "ମେସିନ୍ ଚାଲୁ ହେଉନାହିଁ", "ହଁ", "ନା", "ଧୂଆଁ ବାହାରୁଛି"),
    ("ur", "مشین چل نہیں رہی", "ہاں", "نہیں", "دھواں نکل رہا ہے"),
    ("as", "মেচিনটো চলি থকা নাই, মই কি কৰিম", "হয়", "নহয়", "ধোঁৱা ওলাইছে"),
    ("ne", "मेसिन चलिरहेको छैन", "हुन्छ", "पर्दैन", "धुवाँ आइरहेको छ")])
def test_each_language(code, text, yes, no, danger):
    assert words.language(text) == code and code in tongues.NAMES
    assert words.is_yes(yes) and words.is_no(no) and words.danger(danger) and not words.danger(text)
    assert all(words.is_yes(t) == (i == 0) for i, t in enumerate(tongues.BUTTONS[code]))


def test_a_photo_is_not_smoke():
    assert not words.danger("புகைப்படம் அனுப்புகிறேன்")


def test_hindi_marathi_and_plain_english():
    assert words.language("मशीन चालू नहीं है", "mr") == "hi" and words.language("मशीन बंद", "mr") == "mr"
    assert words.language("Send me warranty card", "hi") == "en" and words.language("warranty card bhej do na bhai", "en") == "hi"


@pytest.mark.parametrize("word", ["yes", "હા", "haan", "ஆமாம்"])
def test_a_bare_yes_is_not_taken_as_the_fault(gym, run, word):
    async def work():
        t = await talk()
        asked = (await t.say("hall ac is broken"))[-1]
        t2 = await spoken(word)
        t2.ids, t2.sent = t.ids, t.sent
        for got in (await t2.say("", kind="voice"), await t.say(word)):
            assert got[-1].endswith("?") and len(await saved(gym)) == 0 and word not in got[-1]
        assert "What is wrong" in asked
    run(work())


def test_one_spoken_word_does_not_change_the_language(gym, run):
    async def work():
        t = await spoken("હા")
        await t.say("", kind="voice")
        assert (await people.at("console:ravi")).language != "gu"
        await t.say("ટ્રેડમિલ ત્રણ ચાલુ થતું નથી")
        assert (await people.at("console:ravi")).language == "gu"
    run(work())


def test_a_voice_note_does_not_move_between_sound_alikes(gym, run):
    async def work():
        t = await spoken("मशीन चालू नहीं है")
        await t.say("", kind="voice")
        t.app.ear = (await spoken("مشین چل نہیں رہی")).app.ear
        await t.say("", kind="voice")
        assert (await people.at("console:ravi")).language == "hi"
        await t.say("مشین چل نہیں رہی")               # typed: they chose these letters
        assert (await people.at("console:ravi")).language == "ur"
    run(work())


def test_bengali_and_assamese_and_hindi_and_nepali():
    assert words.language("মেশিন চালু হচ্ছে না", "as") == "bn" and words.language("ঠিক", "as") == "as"
    assert words.language("मशीन चालू नहीं है", "ne") == "hi" and words.language("ठीक", "ne") == "ne"
    assert not words.is_yes("ہاں؟")
    assert words.language("মেচিনটো চলি থকা নাই") == "as" and words.language("ट्रेडमिल चल्दैन") == "ne"
