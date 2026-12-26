"""Short words must be understood the same way every time."""
import pytest

from saathi.app import words


@pytest.mark.parametrize("text", ["yes", "Yes please!", "ok", "haudu", "haan kar do", "sari", "👍", "👍🏽", "haudu maadi", "yes, tell them",
                                  "go ahead", "हाँ", "हां कर दो", "ಹೌದು", "ಸರಿ, ಮಾಡಿ", "ji haan", "theek hai"])
def test_a_plain_yes(text):
    assert words.is_yes(text) and not words.is_no(text)


@pytest.mark.parametrize("text", ["no", "beda", "nahi", "No, don't tell them", "mat karo", "forget it", "never mind", "leave it", "नहीं", "ಬೇಡ", "👎", "do not", "cancel"])
def test_a_plain_no(text):
    assert words.is_no(text) and not words.is_yes(text)


@pytest.mark.parametrize("text", ["yes but the hall one", "yes no", "ok not now maybe", "haan mat karo", "T3", "", "?", "is it ok",
                                  "no problem with T2", "please", "the third"])
def test_neither(text):
    assert not words.is_yes(text) and not (words.is_no(text) and words.is_yes(text))


def test_a_no_with_more_to_say_is_not_plain():
    assert not words.is_no("no, the hall one") and not words.is_no("it is not starting") and not words.is_no("nahi chal raha")


@pytest.mark.parametrize("text, code", [
    ("the machine is not starting", "en"), ("near the door", "en"), ("the third", "en"), ("T3 chalu nahi ho raha hai", "hi"), ("haan kar do", "hi"),
    ("machine start agtilla", "kn"), ("mooru", "kn"), ("haudu", "kn"), ("मशीन चालू नहीं है", "hi"), ("ಮಶೀನ್ ಸ್ಟಾರ್ಟ್ ಆಗ್ತಿಲ್ಲ", "kn"),
    ("ok", None), ("T3", None), ("👍", None), ("", None), ("Hall AC", None), ("hall AC ge AMC ideya?", "kn"), ("naale bartini", "kn"),
    ("is saal kis vendor ne sabse zyada repair kiya?", "hi"), ("is mahine ka total?", "hi"), ("is machine pe kitna laga", "hi"), ("pichle hafte T3", "hi"),
    ("ee varsha yaava vendor hechu repair madidru?", "kn"), ("bench press elli?", "kn"), ("is the hall AC under AMC?", "en"), ("is it ok", "en"),
    ("which vendor did the most repairs this year?", "en"), ("is Ravi here", "en"), ("list all the items we have", "en"), ("total repair spend", "en"), ("spend on treadmill 1 repairs", "en"), ("total kitna spend hua", "hi")])
def test_language(text, code):
    assert words.language(text) == code


@pytest.mark.parametrize("text", ["smoke is coming from T3", "there are sparks", "it caught fire", "I got a shock", "Ravi is injured",
                                  "dhuan nikal raha hai", "T3 mein aag lag gayi", "current lag raha hai", "chingari aa rahi hai",
                                  "hoge bartide", "benki", "kidi bartide", "धुआं निकल रहा है", "आग लगी है", "झटका लगा", "ಹೊಗೆ ಬರ್ತಿದೆ",
                                  "ಬೆಂಕಿ ಹತ್ತಿದೆ", "ಶಾಕ್ ಹೊಡೀತಿದೆ",
                                  "burnt smell from T3", "motor got burnt", "wire is melting", "jalne ki badbu aa rahi hai", "जलने की बदबू",
                                  "sutta vasane barta ide", "short circuit in hall ac", "current aa raha hai T3 se", "T3 exploded", "blast hua",
                                  "electric current is coming in the handle", "gas leak near AC", "his finger is stuck in the machine",
                                  "he fell and cut his hand", "someone fainted", "Priya fell down", "trainer fell from the machine", "gir gaya", "गिर गया",
                                  "biddaru", "ಬಿದ್ದರು", "gas ki badbu", "गैस लीक", "wire khula hai", "current pass ho raha hai", "ಕರೆಂಟ್ ಬರ್ತಾ ಇದೆ",
                                  "tingling when I touch it", "उंगली फंस गई", "blood on the floor", "broke his leg", "he is not breathing"])
def test_danger(text):
    assert words.danger(text)


@pytest.mark.parametrize("text", ["T3 is not starting", "the fire extinguisher is empty", "the shock absorber is worn", "kharab ho gaya",
                                  "fire alarm battery is low", "kab tak theek hoge", "आगे वाली मशीन बंद है", "it is a firewall", "jal board ka number", "no current is coming", "current nahi aa raha",
                                  "the belt slipped", "the door is stuck", "a screw fell off", "leg press is jammed", "hand dryer is stuck", "child lock is stuck",
                                  "calories burned display is not working", "red light jal rahi hai", "ಕರೆಂಟ್ ಬರ್ತಾ ಇಲ್ಲ", "blood pressure monitor is dead"])
def test_no_danger(text):
    assert not words.danger(text)


def test_asking_if_it_is_safe():
    for text in ("is it safe?", "Can I use it safely?", "safe hai kya", "kya yeh surakshit hai", "यह सुरक्षित है?", "ಸುರಕ್ಷಿತವಾ?", "is it dangerous"):
        assert words.asks_if_safe(text), text
    assert not words.asks_if_safe("is the hall ac under amc?")


def test_the_model_may_not_call_it_safe():
    for text in ("Yes, it is safe to use.", "You can still use it.", "There is no danger.", "It is not dangerous.", "No problem, it is safe to use, do not worry.", "Haan, surakshit hai"):
        assert words.calls_it_safe(text), text
    for text in ("It is not safe to use. Please stop.", "It is under warranty.", "I cannot say it is safe.", "You can still ask FitWorld.", "Please be safe."):
        assert not words.calls_it_safe(text), text


def test_the_model_may_not_claim_to_have_done_it():
    for text in ("I have reported it.", "I've let FitWorld know.", "I have asked FitWorld to come.", "Done! They are coming.", "I've informed FitWorld.", "I will tell the manager.", "Your complaint has been registered.",
                 "Maine complaint bhej diya hai", "मैंने दर्ज कर दिया है", "ಅವರಿಗೆ ತಿಳಿಸಿದ್ದೇನೆ", "Your report is saved."):
        assert words.claims_done(text, looked_up=False), text
    for text in ("It is under warranty until 30 June.", "I do not know.", "I have not saved anything.", "Shall I tell FitWorld?"):
        assert not words.claims_done(text, looked_up=False), text
    assert not words.claims_done("T3 has been reported on Monday.", looked_up=True)
    assert words.claims_done("I have reported it again.", looked_up=True)


@pytest.mark.parametrize("text, claims", [
    ("We reported 0 complaints this year, closed 0 repairs, and paid Rs 0 for them.", False), ("We have recorded Rs 8,050 for repairs.", False),
    ("Humne is saal 6 complaint report ki, Rs 8,050 diya.", False), ("I have told FitWorld about 2 repairs.", True), ("We have sent 1 message to FitWorld.", True),
    ("We spent Rs 500. I have saved it.", True), ("We will report 2 of them.", True), ("Maine 2 complaint report kar di.", True), ("मैंने 2 शिकायत दर्ज कर दी", True)])
def test_statistics_are_no_claim(text, claims):
    assert words.claims_done(text, True, counted=True) is claims


def test_nothing_recorded_claims_nothing():
    assert not words.claims_done("No price has been recorded for it.", False) and words.claims_done("Your complaint has been recorded.", False)
    assert words.claims_done("We reported 2 complaints.", True)            # no statistics were asked for


def test_not_yet_agreed_is_not_noted():
    """Seen with the real model, before the yes."""
    for text in ("The warranty from FitWorld for 2 years from today is noted for the pump.", "I am saving its warranty from FitWorld.", "We're now sending it."):
        assert words.claims_done(text, True) or words.claims_done(text, False), text
    assert words.claims_done("I am saving its warranty.", True) and not words.claims_done("Its place is not noted.", False)
    assert words.CONFIRMS.search("Please confirm to save it.") and words.CONFIRMS.search("Awaiting your confirmation to save it.")


@pytest.mark.parametrize("text, code", [("we bought a new rowing machine", "en"), ("two chairs broke", "en"), ("projector fell down", "en"),
                                        ("new fan aaya hai", "hi"), ("ek new pump add karo", "hi"), ("hosa pump beku", "kn"), ("T3", None)])
def test_a_short_english_message_gets_english_back(text, code):
    """Seen in a scenario: somebody whose language was Hindi wrote English, and was answered in Hindi."""
    assert words.language(text, "hi") == code
