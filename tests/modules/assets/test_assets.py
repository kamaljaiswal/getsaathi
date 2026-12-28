import pytest

from saathi.modules.assets import Asset, everything, find, get, pick, which

T1, T2, T3 = (Asset(1, "T1", "Treadmill 1", "by the window"), Asset(2, "T2", "Treadmill 2", "in the middle"),
              Asset(3, "T3", "Treadmill 3", "near the door"))
AC = Asset(4, "AC1", "Hall AC", "main hall", ("air conditioner",))
WATER = Asset(5, "W1", "Water purifier", "reception", ("RO", "water filter"))
ALL = [T1, T2, T3, AC, WATER]
THREE = [T1, T2, T3]
F1, F2, F3 = Asset(11, "F7", "Fan", "kitchen"), Asset(12, "F9", "Fan", "second floor"), Asset(13, "F12", "Fan", None)


@pytest.mark.parametrize("text", ["3", "three", "third", "the third one", "3rd", "number 3", "no. 3", "T3", "t-3", "t 3", "mooru",
    "mooraneya", "mooraneyadu", "teen", "teesra", "teesra wala", "ಮೂರು", "ಮೂರನೇ", "೩", "तीन", "तीसरा", "३", "near the door", "the one near the door",
    "door", "Treadmill 3", "treadmill three", "third one is making noise", "darwaze ke paas wala", "bagilu hattira", "last one", "it's the third"])
def test_pick_the_third(text):
    assert pick(text, THREE) == T3


@pytest.mark.parametrize("text, asset", [("one", T1), ("ondu", T1), ("first", T1), ("window", T1), ("do", T2), ("eradu", T2),
                                         ("the second one", T2), ("doosra", T2), ("middle one", T2), ("ದೊಡ್ಡದು ಎರಡನೇ", T2)])
def test_pick_others(text, asset):
    assert pick(text, THREE) == asset


@pytest.mark.parametrize("text", ["is the hall ac under amc?", "is treadmill 3 under warranty?", "yes", "ok", "treadmill", "2 and 3", "both",
    "not the third", "mooru alla", "7", "2 days ago it stopped", "third, by the window", "hello", "the one in the corner", "", "?", "the hall ac"])
def test_pick_nothing(text):
    assert pick(text, THREE) is None


def test_pick_without_numbers_in_the_names():
    fans = [F1, F2, F3]
    assert pick("kitchen", fans) == F1 and pick("the first", fans) == F1 and pick("F9", fans) == F2
    assert pick("9", fans) == F2 and pick("second floor", fans) == F2 and pick("third", fans) == F3


def test_an_order_that_can_mean_two_is_not_guessed():
    assert pick("third", [T2, T3, Asset(9, "T4", "Treadmill 4")]) is None


@pytest.mark.parametrize("words, said, want", [
    ("treadmill", "treadmill is not starting", THREE), ("treadmill 3", "treadmill 3 is not starting", [T3]),
    ("treadmill 1", "treadmill is not starting", THREE),                    # the model chose one by itself
    ("T3", "T3 kharab hai", [T3]), ("third treadmill", "the third treadmill stopped", [T3]), ("tredmill 2", "tredmill 2 stopped", [T2]),
    ("treadmill near the door", "treadmill near the door is noisy", [T3]), ("tread mill", "tread mill noise", THREE),
    ("hall ac", "hall ac not cooling", [AC]), ("ac", "the ac is leaking", [AC]), ("hall one", "the hall one is not cooling", [AC]),
    ("hall light", "hall light is broken", []), ("hall ac", "hall light is broken", []), ("RO", "ro leaking", [WATER]),
    ("water purifier", "it is leaking", []), ("water purifier", "the water purifier is leaking", [WATER]),
    ("treadmill 2", "treadmill 3 stopped", [T2, T3]), ("", "treadmill 2 stopped", [T2]), ("", "it stopped", []),
    ("treadmill 7", "treadmill 7 stopped", THREE), ("treadmill", "treadmill stopped 2 days ago", THREE),
    ("treadmill", "ಟ್ರೆಡ್‌ಮಿಲ್ ಸ್ಟಾರ್ಟ್ ಆಗ್ತಿಲ್ಲ", THREE), ("treadmill 1", "ಟ್ರೆಡ್‌ಮಿಲ್ ಸ್ಟಾರ್ಟ್ ಆಗ್ತಿಲ್ಲ", THREE),
    ("treadmill 3", "ಮೂರನೇ ಟ್ರೆಡ್‌ಮಿಲ್ ಸ್ಟಾರ್ಟ್ ಆಗ್ತಿಲ್ಲ", [T3]), ("water purifier", "पानी का फ़िल्टर लीक", [WATER]), ("lift", "lift stopped", [])])
def test_find(words, said, want):
    assert find(words, ALL, said) == want


def test_find_by_floor():
    assert find("fan second floor", [F1, F2, F3]) == [F2] and find("fan", [F1, F2, F3]) == [F1, F2, F3]


def test_which_is_a_sentence():
    assert which(THREE) == "Which one: Treadmill 1 (T1) by the window, Treadmill 2 (T2) in the middle or Treadmill 3 (T3) near the door?"
    assert which([AC, WATER]) == "Which one: Hall AC (AC1) at main hall or Water purifier (W1) at reception?"
    assert "(F1)" in which([Asset(1, "F1", "Fan"), Asset(2, "F2", "Fan")])
    assert "1" not in which([T1] * 9)


def test_from_the_database(gym, run):
    from agentkit.storage import db

    async def work():
        async with db.tx(gym) as c:
            found = await everything(c)
            assert [a.tag for a in found][:6] == ["T1", "T2", "T3", "AC1", "W1", "CB1"] and found[4].also_called == ("RO", "water filter")
            assert await get(c, found[2].id) == found[2]
            with pytest.raises(LookupError):
                await get(c, 999)
    run(work())


def test_naming_another_machine():
    from saathi.modules.assets import Asset, names_another
    t2, t3 = Asset(2, "T2", "Treadmill 2", "in the middle"), Asset(3, "T3", "Treadmill 3", "near the door")
    ac = Asset(4, "AC1", "Hall AC", "main hall", ("air conditioner",))
    ro = Asset(5, "W1", "Water purifier", "reception", ("RO", "water filter"))
    for text in ("not T3, it is the hall ac", "no wait, the hall ac", "treadmill 2 not 3", "T2", "the hall ac is broken"):
        assert names_another(text, t3, [t2, t3, ac, ro]), text
    for text in ("the belt is loose", "the treadmill stops by itself", "T3 makes noise", "it does not start", "noise near the door",
                 "the filter is dirty", "it is leaking near the treadmill"):
        assert not names_another(text, t3, [t2, t3, ac, ro]), text
    assert not names_another("the filter is dirty", ac, [t2, t3, ac, ro]) and names_another("no, the filter", ac, [t2, t3, ac, ro])


def test_a_place_from_the_model_and_the_machine_from_the_person():
    from saathi.modules.assets import Asset, find
    all_ = [Asset(2, "T2", "Treadmill 2", "in the middle"), Asset(3, "T3", "Treadmill 3", "near the door"), Asset(4, "AC1", "Hall AC", "main hall")]
    said = "Treadmill start aagtilla, bagilu hattira iro du"
    assert [a.tag for a in find("bagilu hattira iro du", all_, said)] == ["T3"]
    assert find("the fan", all_, "the fan near the hall ac is noisy") == []


@pytest.mark.parametrize("words, said, want", [
    ("T1", "T1 and T3 both stopped", [T1]), ("T3", "T1 and T3 both stopped", [T3]), ("treadmill 2", "treadmill 1 and 2 are not starting", [T2]),
    ("treadmill 1", "treadmill 1 aur 2 kharab hai", [T1]), ("treadmill 3", "treadmill 1, 2 and 3 stopped", [T3]),
    ("T1", "T1 or T3 is noisy, I am not sure", [T1, T3]), ("treadmill 3", "the treadmill is broken", [T1, T2, T3]),
    ("treadmill 3", "ಟ್ರೆಡ್‌ಮಿಲ್ 3 ಡಿಸ್ಪ್ಲೇ ಆಫ್ ಆಗಿದೆ", [T3]), ("treadmill 2", "ट्रेडमिल 1 और 2 दोनों बंद हो गए", [T2]),
    ("treadmill 3", "ಟ್ರೆಡ್‌ಮಿಲ್ ಸ್ಟಾರ್ಟ್ ಆಗ್ತಿಲ್ಲ", [T1, T2, T3])])
def test_several_named_and_other_scripts(words, said, want):
    """Named one by one, each report is about its own. What the model adds by itself is still asked about."""
    assert find(words, ALL, said) == want


def test_band_hai_is_off_and_no_band():
    from saathi.modules.assets.rules import names_another
    bands = Asset(20, "GB1", "Gym balls and bands", "studio corner")
    all_ = [T1, T2, T3, bands]
    assert find("treadmill", all_, "treadmill band hai") == [T1, T2, T3]
    assert not names_another("nahi abhi bhi band hai", T3, all_)
    assert find("bands", all_, "one of the bands is torn") == [bands] and names_another("no, the bands", T3, all_)
