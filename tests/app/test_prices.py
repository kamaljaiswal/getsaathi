"""A vendor names a price: they confirm it, an admin agrees or not, and it is offered again when the repair is closed."""
import pytest
from test_steps import saved
from test_vendor import everyone, told

from agentkit.storage import db
from saathi.modules import complaints


@pytest.mark.parametrize("words, cost", [
    ("1500", "1500"), ("Rs 1,500", "1500"), ("₹1500", "1500"), ("the belt will cost Rs 1500", "1500"), ("1500/- for the belt", "1500"), ("visit charge will be 300", "300"), ("cost 300 or 400", None), ("charge it for 5 hours", None),
    ("belt ka 3 hazar lagega", "3000"), ("belt is rs. 2.5k", "2500"), ("5", None), ("I need 2 belts", None), ("Rs 500 or Rs 800", None),
    ("model 1500 is needed", None), ("no charge", None), ("4 days for the belt", None)])
def test_reading_a_price(words, cost):
    assert complaints.price(words) == cost


async def named(gym, words="the belt will cost Rs 1500"):
    t = await told(gym)
    assert await t.say(words, who="fitworld") == ["Treadmill 3 at Pragati Gym. You ask Rs 1,500 for this repair. Is that right?"]
    assert (await saved(gym))[0]["quote"] is None        # nothing before their yes
    return t, await everyone(t, "yes", "fitworld")


def test_an_admin_agrees_and_closes_with_it(gym, run):
    async def work():
        t, got = await named(gym)
        assert got["fitworld"] == ["Thank you. I am asking them."] and "ravi" not in got       # staff see no prices
        [asked] = got["suresh"]
        assert asked.startswith("FitWorld asks Rs 1,500 to repair Treadmill 3 (not starting).") and asked.endswith("Do you agree to this price?")
        assert "under their warranty or AMC" in asked and "the belt will cost" in asked
        got = await everyone(t, "yes", "suresh")
        assert got["suresh"] == ["Okay. I have told FitWorld."] and got["fitworld"] == ["Pragati Gym agrees to Rs 1,500 for Treadmill 3. Which day can you come?"]
        assert (await saved(gym))[0]["quote_ok"] is True
        for text in ("tuesday", "yes"):
            await t.say(text, who="fitworld")
        for text in ("it is working now", "yes"):
            got = await everyone(t, text, "ravi")
        assert got["suresh"] == ["Ravi says that Treadmill 3 is working. It is under FitWorld's warranty. Did FitWorld charge the Rs 1,500 you agreed to? I will close it after your answer."]
        await t.say("yes", who="suresh")
        [one] = await saved(gym)
        assert (one["status"], one["amount"]) == ("closed", 1500)
    run(work())


@pytest.mark.parametrize("answers, amount", [(("no", "1200"), 1200), (("1300",), 1300), (("no", "nothing"), 0)])
def test_it_cost_something_else(gym, run, answers, amount):
    async def work():
        t, _ = await named(gym)
        await t.say("yes", who="suresh")
        for text in ("it is working now", "yes"):
            await t.say(text)
        for text in answers:
            await t.say(text, who="suresh")
        [one] = await saved(gym)
        assert (one["status"], one["amount"]) == ("closed", amount)
    run(work())


def test_an_admin_does_not_agree_and_they_write_another(gym, run):
    async def work():
        t, _ = await named(gym)
        got = await everyone(t, "no", "suresh")
        assert got["fitworld"] == ["Pragati Gym does not agree to Rs 1,500 for Treadmill 3. You can write another price."]
        assert "You ask Rs 1,200" in (await t.say("Rs 1200", who="fitworld"))[0]
        assert "FitWorld asks Rs 1,200" in (await everyone(t, "yes", "fitworld"))["suresh"][0]
        assert (await saved(gym))[0]["quote_ok"] is None
    run(work())


def test_read_wrong_it_goes_on_in_their_words(gym, run):
    async def work():
        t = await told(gym)
        await t.say("the belt will cost Rs 1500", who="fitworld")
        got = await everyone(t, "no", "fitworld")
        assert got["fitworld"] == ["Okay. I have passed on your own words instead."]
        assert "the belt will cost Rs 1500" in got["suresh"][0] and (await saved(gym))[0]["quote"] is None
    run(work())


def test_a_newer_price_takes_the_place_of_the_old(gym, run):
    async def work():
        t = await told(gym)
        await t.say("the belt will cost Rs 1500", who="fitworld")
        assert "You ask Rs 1,800" in (await t.say("cost is Rs 1800", who="fitworld"))[-1]
        await t.say("yes", who="fitworld")
        assert (await saved(gym))[0]["quote"] == 1800
    run(work())


def test_a_second_admin_hears_of_it_and_cannot_answer_twice(gym, run):
    async def work():
        async with db.tx(gym) as c:
            await c.execute("insert into person (tenant, name, role, address) values (%s, 'Meena', 'manager', 'console:meena')", (gym,))
        t, got = await named(gym)
        assert got["meena"] == got["suresh"]
        assert (await everyone(t, "yes", "suresh"))["meena"] == ["Suresh agreed to Rs 1,500 from FitWorld for Treadmill 3."]
        got = await everyone(t, "no", "meena")
        assert "fitworld" not in got and (await saved(gym))[0]["quote_ok"] is True
    run(work())


def test_an_admin_closes_it_alone_with_the_agreed_price(gym, run):
    async def work():
        t, _ = await named(gym)
        await t.say("yes", who="suresh")
        assert "Did FitWorld charge the Rs 1,500 you agreed to?" in (await t.say("treadmill 3 is working", who="suresh"))[-1]
        await t.say("yes", who="suresh")
        [one] = await saved(gym)
        assert (one["status"], one["amount"]) == ("closed", 1500)
    run(work())
