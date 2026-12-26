"""Layout adds marks and line breaks, and changes no word."""
import re

import pytest

from agentkit.messages import Outbound
from agentkit.storage import db
from saathi.app.looks import look
from saathi.app.speaking import Speaker

THINGS = {"Treadmill 1", "Treadmill 3", "Hall AC", "Water purifier"}
WORDS = re.compile(r"\w+")


@pytest.mark.parametrize("text, seen", [
    ("Treadmill 3: noisy. It is under FitWorld's warranty until 27 June. Shall I tell FitWorld?",
     "*Treadmill 3*: noisy.\nIt is under FitWorld's warranty until 27 June.\n\nShall I tell FitWorld?"),
    ("Hello FitWorld. This is from Pragati Gym. Treadmill 3, near the door, needs a repair: not starting. Which day can you come?",
     "Hello FitWorld. This is from Pragati Gym. *Treadmill 3*, near the door, needs a repair: not starting.\n\nWhich day can you come?"),
    ("Treadmill 3: चालू नहीं हो रहा है। यह 28 जून तक FitWorld की वारंटी में है। क्या मैं FitWorld को बताऊँ?",
     "*Treadmill 3*: चालू नहीं हो रहा है।\nयह 28 जून तक FitWorld की वारंटी में है।\n\nक्या मैं FitWorld को बताऊँ?"),
    ("3 on record:\n\nCardio:\nTreadmill 1 (T1), by the window\nTreadmill 3 (T3)\nBuilding:\nHall AC (AC1), main hall",
     "*3 on record:*\n\n*Cardio:*\n- Treadmill 1 (T1), by the window\n- Treadmill 3 (T3)\n\n*Building:*\n- Hall AC (AC1), main hall"),
    ("Treadmill 3: noisy. Reported 2 May; fixed.\nHall AC: leaking. Reported 1 May; closed.\nWater purifier: slow. Reported 1 May; closed.",
     "- *Treadmill 3*: noisy. Reported 2 May; fixed.\n- *Hall AC*: leaking. Reported 1 May; closed.\n- *Water purifier*: slow. Reported 1 May; closed."),
    ("Here they are:\n1. Treadmill 1\n2. Hall AC\nTell me which one you mean.", "*Here they are:*\n- Treadmill 1\n- Hall AC\n\nTell me which one you mean."),
    ("Done. I have told FitWorld.", "Done. I have told FitWorld."), ("Okay.", "Okay."), ("", ""),
    ("**Hall AC** is in the main hall.", "*Hall AC* is in the main hall."),
    ('Ravi wrote: "Hall AC burning smell". I asked them to stop using it. Please check now.', 'Ravi wrote: "Hall AC burning smell". I asked them to stop using it. Please check now.')])
def test_how_it_looks(text, seen):
    assert look(text, THINGS) == seen
    if "1." not in text:
        assert WORDS.findall(seen) == WORDS.findall(text)


def test_bold_only_where_whatsapp_shows_it():
    assert "*" not in look("ಇದು Hall ACಗೆ ಸಂಬಂಧಿಸಿದೆ ಮತ್ತು ದುರಸ್ತಿ ಬೇಕು ಎಂದು ಹೇಳಿದ್ದಾರೆ", THINGS) and look("hall ac is cold now", THINGS) == "*hall ac* is cold now"


def test_it_is_laid_out_for_a_phone_and_plain_in_a_terminal(gym, run):
    async def work():
        text, speak = "Treadmill 3: noisy. Nobody covers it. Shall I save it and tell Suresh?", Speaker(None)
        assert (await speak(gym, Outbound("console:ravi", text), False)).text == text
        assert (await speak(gym, Outbound("web:x:ravi", text), False)).text.startswith("*Treadmill 3*: noisy.\n")
        async with db.tx(gym) as c:
            await c.execute("update person set address = 'web:x:ravi' where name = 'Ravi'")
        assert (await speak(None, Outbound("web:x:ravi", text), False)).text.startswith("*Treadmill 3*: noisy.\n")      # as an answer comes
        assert (await speak(None, Outbound("web:x:nobody", "I don't know this number."), False)).text == "I don't know this number."
    run(work())
