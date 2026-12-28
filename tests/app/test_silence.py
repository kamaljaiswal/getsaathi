"""A vendor who gives no day: reminded once, then the managers hear of it and may ask somebody else."""
from datetime import datetime, timedelta

import pytest
from test_steps import CHAT, saved
from test_vendor import everyone, told
from tests_panel import begin, browser, site  # noqa: F401

from agentkit.storage import db, outbox
from saathi.app import morning
from saathi.modules import complaints

NUDGE = "Hello FitWorld. This is from Pragati Gym. Treadmill 3 (T3, RunWell R9) still needs a repair: not starting. Ask for Ravi when you come. Which day can you come?"
SILENT = "FitWorld has given no day for Treadmill 3 (not starting). I have reminded them once. Treadmill 3 is under their warranty or AMC, so a call to them may save money."


async def do(gym, sql, *args):
    async with db.tx(gym) as c:
        await c.execute(sql, args or None)


async def pass_by(gym, hours):
    """So many hours ago everything that has happened until now."""
    ago = timedelta(hours=hours)
    await do(gym, "update complaint set told_at = told_at - %s, nudged_at = nudged_at - %s", ago, ago)
    async with db.tx() as c:
        await c.execute("update inbound set created_at = created_at - %s", (ago,))


async def wake(t, at=11):
    before = len(t.sent)
    await morning.every_place(datetime(2026, 12, 28, at))
    while await outbox.send_one({"console": t}, morning.lost):
        pass
    return [(m.to.split(":")[1], m.text) for m in t.sent[before:] if "renew" not in m.text and "Regular service" not in m.text]


async def knows(gym, vendor):
    """This one repaired the machine before."""
    await do(gym, "insert into complaint (tenant, asset, problem, raised_by, vendor, status, closed_at) select a.tenant, a.id, 'belt', p.id, v.id, 'closed', now() - interval '90 days'"
                  " from asset a, person p, vendor v where a.name = 'Treadmill 3' and p.name = 'Ravi' and v.name = %s", vendor)


def test_reminded_once_then_the_manager_chooses_another(gym, run):
    async def work():
        t = await told(gym)
        await knows(gym, "BikeMitra")
        await do(gym, "update contract set ends = ends + 400 where kind = 'amc'")        # no renewal question in the way
        assert await wake(t) == []                       # just asked
        await pass_by(gym, 3)
        assert await wake(t) == []
        await pass_by(gym, 1)
        assert await wake(t, at=21) == []                # nobody is disturbed at night
        assert await wake(t) == [("fitworld", NUDGE)] and await wake(t) == []
        await pass_by(gym, 4)
        got = await wake(t)
        assert [w for w, _ in got] == ["suresh", "suresh"] and got[0][1] == SILENT
        assert "It is not under BikeMitra's warranty or AMC, so they may charge." in got[1][1] and "Treadmill 3 (T3, RunWell R9) needs a repair" in got[1][1]
        assert t.sent[-1].buttons and not [m for m in t.sent if m.to.endswith("bikemitra")]          # nothing before a yes
        assert await wake(t) == []
        got = await everyone(t, "yes", "suresh")
        assert "Which day can you come?" in got["bikemitra"][0] and got["suresh"] == ["Done. I have written to BikeMitra. I have told FitWorld not to come."]
        now = (await saved(gym))[0]
        assert now["status"] == "told" and now["nudged_at"] is None and now["silent_at"] is None       # the count begins again
        await pass_by(gym, 4)
        assert [w for w, _ in await wake(t)] == ["bikemitra"]
    run(work())


def test_no_leaves_it_as_it_is(gym, run):
    async def work():
        t = await told(gym)
        await knows(gym, "BikeMitra")
        for _ in range(2):
            await pass_by(gym, 4)
            await wake(t)
        await t.say("no", "suresh")
        assert not [m for m in t.sent if m.to.endswith("bikemitra")] and (await saved(gym))[0]["status"] == "told"
    run(work())


def test_nobody_else_knows_it_then_names_are_given(gym, run):
    async def work():
        t = await told(gym)
        await pass_by(gym, 4)
        await wake(t)
        await pass_by(gym, 4)
        assert await wake(t) == [("suresh", f"{SILENT} Please call them, or name another vendor, such as CoolCare or BikeMitra, and I will ask them.")]
    run(work())


def test_a_day_ends_it_and_a_late_day_makes_the_offer_void(gym, run):
    async def work():
        t = await told(gym)
        await knows(gym, "BikeMitra")
        await do(gym, "update contract set ends = ends + 400 where kind = 'amc'")
        for _ in range(2):
            await pass_by(gym, 4)
            await wake(t)
        await t.say("tuesday", "fitworld")
        await t.say("haan", "fitworld")
        await t.say("yes", "suresh")                     # it may be to the news of the day: the question is shown again
        assert (await everyone(t, "yes", "suresh")) == {"suresh": ["That has changed since I asked, so I have not written to anybody about Treadmill 3."]}
        await pass_by(gym, 30)
        assert await wake(t) == []
    run(work())


def test_who_writes_back_is_not_silent(gym, run):
    async def work():
        t = await told(gym)
        await pass_by(gym, 5)
        await t.say("is there parking", "fitworld")
        assert await wake(t) == []
        await pass_by(gym, 4)
        assert await wake(t) == [("fitworld", NUDGE)]
    run(work())


def test_a_price_that_waits_for_a_manager_is_not_their_delay(gym, run):
    async def work():
        t = await told(gym)
        await do(gym, "update complaint set quote = 500")
        await pass_by(gym, 9)
        assert await wake(t) == []
        await do(gym, "update complaint set quote_ok = true")
        assert await wake(t) == [("fitworld", NUDGE)]
    run(work())


def test_two_repairs_make_one_reminder(gym, run):
    async def work():
        t = await told(gym)
        await do(gym, "insert into complaint (tenant, asset, problem, raised_by, vendor, status, told_at) select c.tenant, a.id, 'loud noise', c.raised_by, c.vendor, 'told', now()"
                      " from complaint c, asset a where a.name = 'Exercise bike 1'")
        await pass_by(gym, 4)
        [(who, text)] = await wake(t)
        assert who == "fitworld" and text.splitlines() == ["Hello FitWorld. This is from Pragati Gym. These still need a repair:", "- Treadmill 3 (T3, RunWell R9): not starting",
                                                            "- Exercise bike 1 (CB1, PedalMax U30): loud noise", "Which day can you come?"]
    run(work())


def test_urgent_is_said_kept_and_chased_sooner(gym, run):
    async def work():
        t = await told(gym)
        chat = [(r"mark", ("complaints_report", {"machine": "treadmill 3", "problem": ""})), *CHAT]
        t.app.agents["service"].model = lambda name: type(CHAT_MODEL)(rules=chat)
        assert "It is urgent. Ask for Ravi when you come. Which day can you come?" in (await t.say("mark treadmill 3 as urgent, not starting", "suresh"))[-1]
        got = await everyone(t, "yes", "suresh")
        assert "still needs a repair: not starting. It is urgent." in got["fitworld"][0] and (await saved(gym))[0]["urgent"]
        await pass_by(gym, 1)
        assert [w for w, _ in await wake(t)] == ["fitworld"]
    run(work())


def test_staff_say_it_is_urgent(gym, run):
    async def work():
        t = await told(gym)
        t.app.agents["service"].model = lambda name: type(CHAT_MODEL)(rules=[(r"mark", ("complaints_report", {"machine": "treadmill 3", "problem": ""}))])
        assert (await t.say("mark treadmill 3 as urgent, not starting"))[-1] == "You already reported this (Treadmill 3: not starting). Shall I tell Suresh that it is urgent?"
        got = await everyone(t, "yes", "ravi")
        assert got["suresh"] == ["Ravi says that Treadmill 3 is still not repaired: not starting. It is urgent."] and (await saved(gym))[0]["urgent"]
    run(work())


def test_follow_up_with_a_vendor_means_what_they_have_to_do(gym, run):
    """The model named what was talked of last, which nobody waits for."""
    async def work():
        t = await told(gym)
        t.app.agents["service"].model = lambda name: type(CHAT_MODEL)(rules=[(r"replied", ("complaints_ask", {"machine": "treadmill 1", "vendor": "FitWorld"}))])
        t.app.router.rules.insert(0, (r"replied", "service"))
        assert "Treadmill 3 (T3, RunWell R9) still needs a repair" in (await t.say("FitWorld has not replied, follow up with them", "suresh"))[-1]
    run(work())


@pytest.mark.parametrize("words, is_it", [("it is urgent", True), ("ASAP please", True), ("jaldi bhejo", True), ("ತುರ್ತು", True), ("not urgent", False),
                                          ("the emergency light is broken", False), ("jaldi garam ho jata hai", False)])
def test_what_counts_as_urgent(words, is_it):
    assert complaints.urgent(words) is is_it


def test_an_update_does_not_write_about_old_repairs(gym, run):
    """The real app may hold repairs that are with a vendor for weeks: the new columns count them as dealt with."""
    async def work():
        t = await told(gym)
        await do(gym, "update complaint set told_at = now() - interval '20 days', nudged_at = now(), silent_at = now()")      # as 004.sql leaves them
        assert await wake(t) == []
    run(work())


from agentkit.sarvam.scripted import ScriptedChat  # noqa: E402

CHAT_MODEL = ScriptedChat(rules=[])


def test_the_button_in_the_simulation(site, run):  # noqa: F811
    async def work():
        async with browser() as b:
            assert (await b.post("/demo/later")).status_code == 401
            await begin(b)
            # one repair is with a vendor here: a reminder, then word to the admin, then nothing is left
            assert [(await b.post("/demo/later")).status_code for _ in range(3)] == [200, 200, 409]
    run(work())
