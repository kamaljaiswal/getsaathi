"""\"Is it working now?\" answered in a language of theirs: understood by code, or else through English."""
import pytest
from test_steps import saved
from test_vendor import everyone, told

from saathi.app import names

IN_ENGLISH = {"হ্যাঁ, এখন কাজ করছে": "Yes, it is working now", "না, এখনও কাজ করছে না": "No, it is not working yet", "machine chaal eega thumba olledu": "The machine is good now"}


async def asked(gym):
    t = await told(gym)
    await t.say("kaam ho gaya", who="fitworld")
    assert (await everyone(t, "yes", "fitworld"))["ravi"][0].endswith("Is it working now?")
    return t


@pytest.fixture
def english(monkeypatch):
    seen = []

    async def into(text, language):
        seen.append((text, language))
        return IN_ENGLISH[text]
    monkeypatch.setattr(names, "into_english", into)
    return seen


@pytest.mark.parametrize("words, language", [("haudu, kelasa maadtide", None), ("হ্যাঁ, এখন কাজ করছে", "bn"), ("machine chaal eega thumba olledu", "kn")])
def test_yes_it_works(gym, run, english, words, language):
    async def work():
        t = await asked(gym)
        got = await everyone(t, words, "ravi")
        assert "Did FitWorld charge anything?" in got["suresh"][0] and (await saved(gym))[0]["status"] == "fixed"
        assert english == ([(words, language)] if language else [])          # what code can read needs no translation
    run(work())


@pytest.mark.parametrize("words", ["nahi abhi bhi band hai", "kelasa maadtilla", "না, এখনও কাজ করছে না"])
def test_no_it_does_not(gym, run, english, words):
    async def work():
        t = await asked(gym)
        assert "Shall I tell FitWorld again?" in (await t.say(words))[0]
        assert (await saved(gym))[0]["status"] == "told"
    run(work())


def test_a_translation_that_fails_closes_nothing(gym, run, monkeypatch):
    async def down(text, language):
        raise TimeoutError
    monkeypatch.setattr(names, "into_english", down)

    async def work():
        t = await asked(gym)
        await t.say("হ্যাঁ, এখন কাজ করছে")
        assert (await saved(gym))[0]["status"] == "told"
    run(work())
