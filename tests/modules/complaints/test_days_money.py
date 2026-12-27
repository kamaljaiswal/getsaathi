from datetime import date, timedelta

import pytest

from saathi.modules.complaints import days, money, state

MONDAY = date(2026, 12, 28)


@pytest.mark.parametrize("text, ahead", [
    ("tomorrow", 1), ("kal aaunga", 1), ("Mangalwar ko", 1), ("naale bartini", 1), ("Tuesday 11 am", 1), ("on the 29th", 1), ("29 December", 1),
    ("dec 30", 2), ("30/12", 2), ("day after tomorrow", 2), ("parso", 2), ("2 din baad", 2), ("nadiddu", 2), ("in 3 days", 3), ("monday", 7),
    ("Tuesday the 29th", 1), ("Mangalavaara", 1), ("मंगलवार को", 1), ("ನಾಳೆ ಬರ್ತೀನಿ", 1), ("today", 0), ("kal 10.30", 1), ("come tomorrow 4.30 pm", 1), ("29.12.2026", 1), ("1st january", 4)])
def test_a_day(text, ahead):
    assert days.find(text, MONDAY) == MONDAY + timedelta(days=ahead)


@pytest.mark.parametrize("text", ["ok", "5 baje", "31/2", "tuesday or wednesday", "not tomorrow", "Tuesday the 30th", "will tell you", "", "2 people will come", "naale baralla", "ನಾಳೆ ಬರಲ್ಲ",
                                  "kal nai aa sakta", "कल नही आऊंगा", "tomorrow isn't possible", "unable to come tomorrow", "except monday", "in 1-2 days",
                                  "2-3 din mein", "between 10-1", "kal aaya tha", "I came on monday", "on the 3rd floor"])
def test_no_clear_day(text):
    assert days.find(text, MONDAY) is None


@pytest.mark.parametrize("text, cost", [("no", "0"), ("kuch nahi", "0"), ("free", "0"), ("500", "500"), ("Rs 1,500", "1500"), ("1.5k", "1500"),
                                        ("2 hazaar", "2000"), ("yes 750", "750"), ("they did not charge anything", "0"), ("499.50", "499.50"),
                                        ("yes", None), ("500 and 200", None), ("it is not working", None), ("I don't know", None), ("9100000000", None),
                                        ("Treadmill 3 is still not working", None), ("call me at 5", None), ("is it 500?", None), ("not 500", None), ("1 lakh", "100000"),
                                        ("2 days work, no charge", None), ("10 am", None), ("9845012", None), ("Rs.500", "500"), ("Rs.1,500", "1500"), ("500/-", "500")])
def test_money(text, cost):
    assert money.amount(text) == cost


@pytest.mark.parametrize("text, works", [
    ("it is working again", True), ("koi problem nahi, theek hai", True), ("yes it is working fine", True), ("ho gaya, sari aytu", True),
    ("it is still not working", False), ("chal nahi raha", False), ("start aagtilla", False), ("same problem", False), ("it works but it is noisy", False),
    ("nahi, sab theek hai", None), ("will it start tomorrow", None), ("is it working?", None), ("it will be working tomorrow", None), ("hello", None),
    ("haudu, kelasa maadtide", True), ("kelsa madta ide", True), ("haudu, chennagide", True), ("ಹೌದು, ಕೆಲಸ ಮಾಡ್ತಿದೆ", True), ("kelasa maadtilla", False),
    ("illa innu haage ide", False), ("ಕೆಲಸ ಮಾಡುತ್ತಿಲ್ಲ", False), ("haudu, sound maadtide", None), ("kelasa maadtideya", None),
    ("nahi abhi bhi band hai", False), ("नहीं अभी भी बंद है", False), ("no still broken", False), ("no problem", True), ("nahi koi problem nahi", True)])
def test_does_it_work(text, works):
    assert state.works(text) is works
