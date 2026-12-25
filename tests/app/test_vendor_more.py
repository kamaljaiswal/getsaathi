"""What a second reader found: answers that closed the wrong thing, or reached the wrong person."""
from pathlib import Path

import pytest
from test_steps import saved
from test_vendor import everyone, told

from agentkit import drafts
from agentkit.messages import Outbound
from agentkit.storage import db
from saathi.app import sample, vendor
from saathi.app.settings import settings
from saathi.modules import complaints, people

ASKED = ("it is working now", "yes")


async def do(gym, sql, *args):
    async with db.tx(gym) as c:
        await c.execute(sql, args or None)


async def two(gym):
    """A second fault on treadmill 3."""
    await do(gym, "insert into complaint (tenant, asset, problem, raised_by, vendor, status, told_at) select %s, a.id, 'noisy', p.id, v.id, 'told', now()"
                  " from asset a, person p, vendor v where a.tag = 'T3' and p.name = 'Ravi' and v.name = 'FitWorld'", gym)


@pytest.mark.parametrize("words", ["Treadmill 3 is still not working", "treadmill 1 is not starting", "call me at 5", "is it 500?", "not 500", "cancel", "mat karo"])
def test_nothing_unclear_closes_it(gym, run, words):
    async def work():
        t = await told(gym, *ASKED)
        await t.say(words, who="suresh")
        [one] = [r for r in await saved(gym) if r["problem"] == "not starting"]
        assert (one["status"], one["amount"]) == ("fixed", None)
    run(work())


def test_a_question_from_before_does_not_count(gym, run):
    async def work():
        await do(gym, "insert into person (tenant, name, role, address) values (%s, 'Meena', 'manager', 'console:meena')", gym)
        t = await told(gym, *ASKED)
        await t.say("it is still not working", who="suresh")
        await t.say("yes", who="suresh")
        for _ in range(2):
            await t.say("no", who="meena")
        assert (await saved(gym))[0]["status"] == "told"
    run(work())


def test_a_second_done_is_not_asked_after_the_first_was_answered(gym, run):
    async def work():
        t = await told(gym, )
        for text in ("done", "yes", "done", "yes"):
            await t.say(text, who="fitworld")
        assert "again?" in (await t.say("no"))[0]
        assert not [x for x in await t.say("yes") if "Is it working now?" in x]
    run(work())


def test_is_it_working(gym, run):
    async def work():
        t = await told(gym)
        for text in ("done", "yes"):
            await t.say(text, who="fitworld")
        assert await t.say("yes it is working fine") == ["Good. I am asking Suresh to close it."]
    run(work())


def test_two_faults_on_one_machine(gym, run):
    async def work():
        t = await told(gym)
        await two(gym)
        assert "Treadmill 3 (not starting, noisy) at Pragati Gym" in (await t.say("tuesday", who="fitworld"))[0]
        await t.say("yes", who="fitworld")
        assert [r["status"] for r in await saved(gym)] == ["visit", "visit"]
        await t.say("done", who="fitworld")
        got = await everyone(t, "yes", "fitworld")
        assert got["ravi"] == ["FitWorld says that Treadmill 3 (not starting) is repaired. Is it working now?"]
        assert "Treadmill 3 (noisy)" in (await t.say("yes"))[-1]
        await t.say("yes")
        assert [r["status"] for r in await saved(gym)] == ["fixed", "fixed"]
        assert "(noisy)" in (await t.say("no", who="suresh"))[-1]
        await t.say("500", who="suresh")
        assert sorted((r["status"], r["amount"]) for r in await saved(gym)) == [("closed", 0), ("closed", 500)]
    run(work())


def test_staff_never_read_a_price(gym, run):
    async def work():
        t = await told(gym)
        await t.say("cannot do this for less than 5000 rupees", who="fitworld")
        got = await everyone(t, "yes", "fitworld")
        assert "5000" in got["suresh"][0] and "5000" not in got["ravi"][0]
    run(work())


def test_only_the_request_itself_counts_as_not_told(gym, run):
    async def work():
        await told(gym)
        async with db.tx(gym) as c:
            [x] = await complaints.waiting(c, 1)
            assert await complaints.not_told(c, Outbound("console:fitworld", "Thank you.", about={"complaint": x.id}), True) == []
            assert await complaints.not_told(c, Outbound("console:fitworld", "Hello", about={"complaint": x.id, "request": True}), True)
    run(work())


def test_the_reporter_has_left(gym, run):
    async def work():
        t = await told(gym)
        await do(gym, "update person set active = false where name = 'Ravi'")
        await t.say("done", who="fitworld")
        got = await everyone(t, "yes", "fitworld")
        assert "ravi" not in got and "FitWorld says that Treadmill 3 is working" in got["suresh"][0]
    run(work())


def test_an_old_question_does_not_block_a_new_one(gym, run):
    async def work():
        t = await told(gym)
        await t.say("T3 is not starting", who="suresh")
        await do(gym, "update draft set created_at = now() - interval '3 days' where state = 'open'")
        await t.say("it is working now")
        assert "did FitWorld charge anything?" in (await everyone(t, "yes", "ravi"))["suresh"][0]
    run(work())


def test_yes_with_an_hour_and_a_promise_to_tell(gym, run):
    async def work():
        t = await told(gym)
        got = await everyone(t, "is it extra tomorrow?", "fitworld")
        assert "is it extra tomorrow?" in got["suresh"][0] and got["fitworld"] == ["Thank you. I have passed it on."]
        await t.say("tuesday", who="fitworld")
        got = await everyone(t, "yes, 11 am", "fitworld")
        assert (await saved(gym))[0]["status"] == "visit" and "11 am" in " ".join(got["suresh"])
        await t.say("done", who="fitworld")
        await t.say("yes", who="fitworld")
        assert await t.say("thanks", who="fitworld") == ["Thank you."]
    run(work())


def test_a_vendor_of_two_places(gym, run):
    file = Path(__file__).parents[2] / "sample" / "office.yaml"
    other = sample.load(settings().owner_url, file, prefix="b")

    async def work():
        t = await told(gym)
        await do(other, "update vendor set address = 'console:fitworld' where name = 'PrintWell'")
        await do(other, "insert into complaint (tenant, asset, problem, raised_by, vendor, status, told_at) select %s, a.id, 'jammed', p.id, v.id, 'told', now()"
                        " from asset a, person p, vendor v where a.tag = 'P1' and p.role = 'staff' and v.name = 'PrintWell' and a.tenant = p.tenant and v.tenant = p.tenant", other)
        await t.say("tuesday", who="fitworld")
        async with db.tx(gym) as c:
            draft = await db.one(c, "select id, version from draft where state = 'open'")
        await do(other, "insert into outbound (tenant, source, n, recipient, body, state, sent_at) values (%s, 'x', 1, 'console:fitworld',"
                        " '{\"text\": \"Which day?\"}', 'accepted', now())", other)
        assert "Printer at Neem Tree" in (await t.say("the printer, wednesday", who="fitworld"))[0]
        assert "Treadmill 3 at Pragati" in (await t.say("treadmill 3 thursday", who="fitworld"))[-1]
        assert draft
    run(work())


def test_the_hour_is_told_too(gym, run):
    async def work():
        t = await told(gym)
        assert await t.say("kal 11 baje aa jaunga", who="fitworld") == ["Treadmill 3 at Pragati Gym: you come on Tuesday, 29 December at 11 am. Is that right?"]
        got = await everyone(t, "haan", "fitworld")
        assert got["ravi"] == got["suresh"] == ["FitWorld will come for Treadmill 3 on Tuesday, 29 December at 11 am."]
        got = await everyone(t, "sorry 4.30 pm", "fitworld")           # only another hour: the same day
        assert "Tuesday, 29 December at 4:30 pm" in got["fitworld"][0]
        assert "now come" in (await everyone(t, "yes", "fitworld"))["ravi"][0]
        await everyone(t, "wednesday", "fitworld")               # another day without an hour: the old hour is not kept
        assert (await everyone(t, "yes", "fitworld"))["ravi"] == ["FitWorld will now come for Treadmill 3 on Wednesday, 30 December."]
    run(work())


def test_a_yes_with_the_hour_is_one_answer(gym, run):
    async def work():
        t = await told(gym)
        await t.say("tuesday", who="fitworld")
        got = await everyone(t, "yes, 11 am", "fitworld")
        assert got["suresh"] == ["FitWorld will come for Treadmill 3 on Tuesday, 29 December at 11 am."]
    run(work())


def test_a_vendors_photo_is_not_lost_in_silence(gym, run):
    async def work():
        t = await told(gym)
        assert await t.say("", who="fitworld", kind="photo") == [vendor.NO_PHOTO]
        assert (await t.say("tuesday", who="fitworld", kind="photo"))[-1] == vendor.NO_PHOTO
    run(work())


def test_a_manager_with_another_question_open_hears_that_one_waits(gym, run):
    async def work():
        t = await told(gym)
        suresh = await people.at("console:suresh")
        async with db.tx(gym) as c:
            await drafts.start(c, suresh, "assets.register", {})                  # "You are adding a new asset. What is it called?" stays open
        before = len(t.sent)
        await t.say("it is working now")
        await t.say("yes")
        got = [m.text for m in t.sent[before:] if m.to == "console:suresh"]
        assert got[0].startswith("Ravi says that Treadmill 3") and "after you answer this" in got[0], got
        assert got[1] == "You are adding a new asset. What is it called?"                                    # and what he has to answer first
        assert any("Treadmill 3" in m and "close" in m.lower() for m in await t.say("no", who="suresh"))
    run(work())


@pytest.mark.parametrize("action", ["assets.register", "cover.record"])
def test_leaving_a_half_filled_form_does_not_fail(gym, run, action):
    async def work():
        t = await told(gym)
        suresh = await people.at("console:suresh")
        async with db.tx(gym) as c:
            await drafts.start(c, suresh, action, {})
        assert len(await t.say("no", who="suresh")) == 1                          # they had not seen it: it is shown
        assert await t.say("no", who="suresh")                                    # now it is an answer
        async with db.tx(gym) as c:
            assert not await drafts.current(c, suresh)
    run(work())
