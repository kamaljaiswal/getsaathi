from datetime import date, timedelta

import pytest

from saathi.modules.complaints import days, money

MONDAY = date(2026, 12, 28)


@pytest.mark.parametrize("text, ahead", [
    ("tomorrow", 1), ("kal aaunga", 1), ("Mangalwar ko", 1), ("naale bartini", 1), ("Tuesday 11 am", 1), ("on the 29th", 1), ("29 December", 1),
    ("dec 30", 2), ("30/12", 2), ("day after tomorrow", 2), ("parso", 2), ("2 din baad", 2), ("nadiddu", 2), ("in 3 days", 3), ("monday", 7),
    ("Tuesday the 29th", 1), ("मंगलवार को", 1), ("ನಾಳೆ ಬರ್ತೀನಿ", 1), ("today", 0), ("1st january", 4)])
def test_a_day(text, ahead):
    assert days.find(text, MONDAY) == MONDAY + timedelta(days=ahead)


@pytest.mark.parametrize("text", ["ok", "5 baje", "31/2", "tuesday or wednesday", "not tomorrow", "Tuesday the 30th", "will tell you", "", "2 people will come"])
def test_no_clear_day(text):
    assert days.find(text, MONDAY) is None


@pytest.mark.parametrize("text, cost", [("no", "0"), ("kuch nahi", "0"), ("free", "0"), ("500", "500"), ("Rs 1,500", "1500"), ("1.5k", "1500"),
                                        ("2 hazaar", "2000"), ("yes 750", "750"), ("they did not charge anything", "0"), ("499.50", "499.50"),
                                        ("yes", None), ("500 and 200", None), ("it is not working", None), ("I don't know", None), ("9100000000", None)])
def test_money(text, cost):
    assert money.amount(text) == cost
