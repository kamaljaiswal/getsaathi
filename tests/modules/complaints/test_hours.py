"""The hour a vendor names."""
from datetime import date, time

import pytest

from saathi.modules.complaints import days


@pytest.mark.parametrize("words, hour", [
    ("kal 11 baje", time(11)), ("tomorrow 4.30 pm", time(16, 30)), ("naale 11 gantege", time(11)), ("shaam ko 5 baje", time(17)), ("Tuesday at 10:30", time(10, 30)),
    ("kal 4 baje", time(16)), ("ಬೆಳಗ್ಗೆ 9 ಗಂಟೆಗೆ", time(9)), ("कल सुबह 10 बजे", time(10)), ("12 baje", time(12)), ("subah 7 baje", time(7)),
    ("29/12/2026", None), ("29.12.2026", None), ("in 2 hours", None), ("2 ghante mein", None), ("between 10 am and 12 pm", None), ("visit 300", None), ("13 pm", None)])
def test_the_hour(words, hour):
    assert days.find_time(words) == hour


def test_it_is_said_simply():
    assert days.say(date(2026, 12, 29), time(16, 30)) == "Tuesday, 29 December at 4:30 pm" and days.say(date(2026, 12, 29)) == "Tuesday, 29 December"
