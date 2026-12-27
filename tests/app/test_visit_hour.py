"""An hour that is over is no visit. Seen in the simulation: "today 4 pm" was taken at 5:32 pm."""
from datetime import datetime, time

import pytest
from test_steps import saved
from test_vendor import everyone, told
from tests_panel import site  # noqa: F401
from test_voice import KEY, VENDOR, begin, browser, ring, voice  # noqa: F401

from agentkit.storage import db
from saathi.modules.complaints import visit

OVER = "Monday, 28 December at 4 pm has already passed. Which day and time can you come? It is for Treadmill 3 at Pragati Gym."


@pytest.fixture
def clock(monkeypatch):
    """clock("17:32"): what the clock shows in the place, on the day of the tests."""
    def at(shown):
        async def now(c):
            return datetime.combine(await db.today(c), time.fromisoformat(shown))
        monkeypatch.setattr(db, "now", now)
    return at


@pytest.mark.parametrize("again, day, noted", [
    ("6 pm", "Monday, 28 December at 6 pm", time(18)), ("today 6 pm", "Monday, 28 December at 6 pm", time(18)),
    ("kal 11 baje", "Tuesday, 29 December at 11 am", time(11)), ("tomorrow", "Tuesday, 29 December.", None)])
def test_an_hour_that_is_over_is_asked_about(gym, run, clock, again, day, noted):
    async def work():
        t = await told(gym)
        clock("17:32")
        got = await everyone(t, "aaj aaunga 4 pm", "fitworld")
        assert got == {"fitworld": [OVER]} and (await saved(gym))[0]["status"] == "told"      # nobody else hears of it
        [asked] = await t.say(again, who="fitworld")
        assert f"You will come on {day}" in asked and "Is that right?" in asked
        await t.say("yes", who="fitworld")
        [x] = await saved(gym)
        assert (x["status"], x["visit_time"]) == ("visit", noted)
    run(work())


def test_a_yes_that_comes_after_the_hour(gym, run, clock):
    async def work():
        t = await told(gym)
        clock("15:50")
        assert "at 4 pm. Is that right?" in (await t.say("aaj aaunga 4 pm", who="fitworld"))[0]
        clock("17:32")
        assert await t.say("yes", who="fitworld") == [OVER] and (await saved(gym))[0]["status"] == "told"
    run(work())


def test_today_without_an_hour_is_still_a_day(gym, run, clock):
    async def work():
        t = await told(gym)
        clock("17:32")
        assert "You will come on Monday, 28 December. Is that right?" in (await t.say("aaj aaunga", who="fitworld"))[0]
        assert await t.say("yes, 4 pm", who="fitworld") == [OVER]
    run(work())


def test_on_a_call_too(voice, run, clock):   # noqa: F811
    async def work():
        async with browser() as b:
            t = await begin(b)
            token = (await ring(b, t, VENDOR))["pass"]
            clock("17:32")
            said = {"pass": token, "day": "today", "at": "4 pm"}
            reply = (await b.post("/voice/visit_day", json=said, headers=KEY)).json()
            assert reply["done"] is False and "has already passed" in reply["say"]
            asked = (await b.post("/voice/visit_day", json=said | {"at": "6 pm"}, headers=KEY)).json()
            assert (await b.post("/voice/visit_day", json=said | {"at": "6 pm", "yes": "yes", "draft": asked["draft"]}, headers=KEY)).json()["done"] is True
    run(work())


def test_the_clock_is_the_one_of_the_place(gym, run, monkeypatch):
    monkeypatch.setattr(db, "_fixed_today", None)

    async def work():
        async with db.tx(gym) as c:
            here = await db.now(c)
            utc = (await db.one(c, "select now() at time zone 'UTC' as at"))["at"]
            assert (here - utc).total_seconds() == 5.5 * 3600 and here.date() == await db.today(c)
            assert not visit._passed({"day": here.date().isoformat()}, here)
    run(work())


def test_tomorrow_at_4_in_bengali(gym, run, clock):
    """The day was not read, and then their yes was a yes to nothing: "Which day can you come?" came three times."""
    async def work():
        t = await told(gym)
        clock("17:32")
        [asked] = await t.say("কালকে 4টায় যাবো।", who="fitworld")
        assert "You will come on Tuesday, 29 December at 4 pm. Is that right?" in asked
        await t.say("হ্যাঁ।", who="fitworld")
        [x] = await saved(gym)
        assert (x["status"], x["visit_day"].day, x["visit_time"]) == ("visit", 29, time(16))
    run(work())
