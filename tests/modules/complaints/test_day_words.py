"""A day and an hour in every language we answer in. Seen in the simulation: "কালকে 4টায় যাবো" got "Which day can you come?"."""
from datetime import date, time, timedelta

import pytest

from saathi.modules.complaints import days

MONDAY = date(2026, 12, 28)


@pytest.mark.parametrize("text, ahead, hour", [
    ("কালকে 4টায় যাবো।", 1, 16), ("আগামীকাল বিকেল ৪টা", 1, 16), ("মঙ্গলবার সকালে আসব", 1, None), ("কাল রাত 8টায়", 1, 20),
    ("उद्या दुपारी 4 वाजता येईन", 1, 16), ("गुरुवारी येतो", 3, None), ("भोलि 4 बजे आउँछु", 1, 16), ("બુધવારે સવારે 11 વાગ્યે આવીશ", 2, 11), ("ਕੱਲ੍ਹ ਸ਼ਾਮ 5 ਵਜੇ ਆਵਾਂਗਾ", 1, 17),
    ("ମୁଁ କାଲି ସକାଳ 10-ଟାରେ ଆସିବି।", 1, 10), ("நாளைக்கு 4 மணிக்கு வருவேன்", 1, 16), ("நாளை மறுநாள் வருவேன்", 2, None), ("వెళ్తాను రేపు 4 గంటలకు", 1, 16), ("ఈ రోజు సాయంత్రం 6 గంటలకు", 0, 18),
    ("നാളെ രാവിലെ 11 മണിക്ക് വരാം", 1, 11), ("کل، شام 4 بجے آؤں گا۔", 1, 16), ("মই শুকুৰবাৰে আহিম", 4, None), ("30 ডিসেম্বর আসব", 2, None), ("रात 8 बजे कल", 1, 20)])
def test_a_day_in_their_own_language(text, ahead, hour):
    assert days.find(text, MONDAY) == MONDAY + timedelta(days=ahead)
    assert days.find_time(text) == (time(hour) if hour else None)


@pytest.mark.parametrize("text", ["কাল আসতে পারব না", "उद्या येणार नाही", "நாளைக்கு வர முடியாது", "రేపు రాలేను", "നാളെ വരില്ല", "کل نہیں آ سکتا", "গতকাল এসেছিলাম", "काल आलो होतो",
                                  "2টা মেশিন", "সোমবার বা মঙ্গলবার", "কালো রঙের মেশিন"])
def test_no_day_is_read(text):
    assert days.find(text, MONDAY) is None and days.find_time(text) is None


@pytest.mark.parametrize("text, at", [
    ("चार बजे", time(16)), ("kal chaar baje", time(16)), ("saadhe chaar baje", time(16, 30)), ("साढ़े चार बजे", time(16, 30)), ("sadhe 4 baje", time(16, 30)), ("sawa das baje", time(10, 15)),
    ("paune paanch baje", time(16, 45)), ("dhai baje", time(14, 30)), ("tomorrow at four pm", time(16)), ("naalku gantege", time(16)), ("ನಾಲ್ಕು ಗಂಟೆಗೆ", time(16)), ("কাল চারটায় আসব", time(16)),
    ("நாளை நான்கு மணிக்கு", time(16)), ("రేపు నాలుగు గంటలకు", time(16)), ("do din baad", None), ("two people will come", None), ("ek machine", None)])
def test_an_hour_in_words(text, at):
    assert days.find_time(text) == at
