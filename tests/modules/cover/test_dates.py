"""The days of a paper, from words. 28 December 2026 is today."""
from datetime import date

import pytest

from saathi.modules.cover.dates import span

TODAY = date(2026, 12, 28)


@pytest.mark.parametrize("until, since, starts, ends", [
    ("31 March 2027", "", None, date(2027, 3, 31)), ("31/03/2027", "", None, date(2027, 3, 31)), ("till 31 march", "", None, date(2027, 3, 31)),
    ("March 2027", "", None, date(2027, 3, 31)), ("march 31, 2027", "", None, date(2027, 3, 31)), ("२०२७ मार्च", "", None, date(2027, 3, 31)),
    ("३१ मार्च २०२७", "", None, date(2027, 3, 31)), ("31 ಮಾರ್ಚ್ 2027", "", None, date(2027, 3, 31)),
    ("1 year", "", TODAY, date(2027, 12, 27)), ("ek saal", "", TODAY, date(2027, 12, 27)), ("2 साल", "", TODAY, date(2028, 12, 27)),
    ("ಒಂದು ವರ್ಷ", "", TODAY, date(2027, 12, 27)), ("1.5 years", "today", TODAY, date(2028, 6, 27)),
    ("6 months", "1 jan", date(2027, 1, 1), date(2027, 6, 30)), ("1 year", "15 august", date(2026, 8, 15), date(2027, 8, 14)),
    ("1 year from 1 April 2026", "", date(2026, 4, 1), date(2027, 3, 31)),
    ("from 1 April 2026 to 31 March 2027", "", date(2026, 4, 1), date(2027, 3, 31)),
    ("31 feb 2027", "", None, None), ("next year", "", None, None), ("2 or 3 months", "", TODAY, date(2027, 3, 27)),
    ("marketing", "", None, None), ("2 months or 3 months", "", None, None), ("1 year", "last month", None, None), ("", "", None, None)])
def test_when_it_ends(until, since, starts, ends):
    assert span(until, since, TODAY) == (starts, ends)
