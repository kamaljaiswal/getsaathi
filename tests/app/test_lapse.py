"""Nobody answers: the one asked is reminded, the one waiting is told. An agent fails: one honest line, and it is logged."""
import psycopg
import pytest
from test_steps import CHAT, Talk

from agentkit import drafts
from agentkit.agent import AgentFailed
from agentkit.sarvam.scripted import ScriptedChat, ScriptedRouter
from agentkit.storage import db, outbox
from saathi.app import morning, phrases, wiring
from saathi.app.settings import settings
from saathi.modules import people

SAYS = "Nobody has approved bench, so it is not saved. If it is still needed, please talk to Suresh, then tell me again."


async def begin():
    return Talk(await wiring.build(lambda: ScriptedChat(rules=CHAT), ScriptedRouter([(r"starting|broken", "service"), (r"where", "general")])))


async def do(gym, sql, *args):
    async with db.tx(gym) as c:
        await c.execute(sql, args or None)


@pytest.fixture(autouse=True)
def no_service(gym, run):
    """These are about questions nobody answers; service reminders are in test_upkeep."""
    run(do(gym, "update service_plan set every = null, due = null"))


async def older(gym, hours):
    await do(gym, "update draft set created_at = created_at - make_interval(hours => %s)", hours)


async def wake(t, gym):
    before = len(t.sent)
    await morning.one_place(gym)
    while await outbox.send_one({"console": t}, morning.lost):
        pass
    return [(m.to.split(":")[1], m.text) for m in t.sent[before:]]


async def ravi_asks(t, gym):
    async with db.tx(gym) as c:
        me = next(p for p in await people.everyone(c) if p.name == "Ravi")
        out = await people.ask_managers(c, me, "assets.register", {"name": "bench", "place": "hall"}, "Bench")
        await outbox.put(c, gym, "asked", out)
    while await outbox.send_one({"console": t}):
        pass


async def quiet(gym):
    """Only what waits for somebody: no renewal of the sample's papers. The app may not delete them, so the owner does."""
    with psycopg.connect(settings().owner_url, autocommit=True) as c:
        c.execute("delete from contract")


def test_reminded_once_then_told(gym, run):
    async def work():
        t = await begin()
        await quiet(gym)
        await ravi_asks(t, gym)
        assert await wake(t, gym) == []                  # it is new
        await older(gym, 7)
        got = await wake(t, gym)
        assert got[0] == ("suresh", morning.STILL) and "Shall I add it?" in got[1][1] and t.sent[-1].buttons
        assert await wake(t, gym) == []                  # once only
        await older(gym, 18)
        assert await wake(t, gym) == [("ravi", SAYS)]
        assert await wake(t, gym) == []
    run(work())


def test_told_when_the_last_manager_has_let_it_lapse(gym, run):
    async def work():
        t = await begin()
        await quiet(gym)
        await do(gym, "insert into person (tenant, name, role, address, language) values (%s, 'Meena', 'manager', 'console:meena', 'en')", gym)
        await ravi_asks(t, gym)
        await older(gym, 25)
        got = await wake(t, gym)
        assert [w for w, _ in got] == ["ravi"] and "Suresh and Meena" in got[0][1]
    run(work())


def test_no_news_after_an_answer(gym, run):
    async def work():
        t = await begin()
        await quiet(gym)
        await do(gym, "insert into person (tenant, name, role, address, language) values (%s, 'Meena', 'manager', 'console:meena', 'en')", gym)
        for answer in ("yes", "no"):
            await ravi_asks(t, gym)
            await t.say(answer, "meena")
            await older(gym, 25)
            assert [x for _, x in await wake(t, gym) if "Nobody" in x] == []
    run(work())


def test_their_own_question_lapses_quietly(gym, run):
    async def work():
        t = await begin()
        await quiet(gym)
        await t.say("T3 is not starting")
        await older(gym, 25)
        assert await wake(t, gym) == []
    run(work())


def test_a_vendors_repair_that_nobody_confirms(gym, run):
    async def work():
        t = await begin()
        await quiet(gym)
        await t.say("T3 is not starting")
        await t.say("yes")
        async with db.tx(gym) as c:
            me = next(p for p in await people.everyone(c) if p.name == "Ravi")
            x = (await db.one(c, "select id, status from complaint"))
            await drafts.ask(c, me, me, "complaints.fix", {"complaint": x["id"], "vendor_says": "FitWorld"})
        await older(gym, 25)
        [(who, text)] = await wake(t, gym)
        assert who == "suresh" and text.startswith("FitWorld said that Treadmill 3 is working again, but nobody has confirmed it")
    run(work())


def fails(t, after_tools=False):
    """Every agent breaks, before or after its tool call."""
    for agent in t.app.agents.values():
        real = agent.answer

        async def answer(me, messages, done=(), real=real):
            if after_tools:
                await real(me, messages, done)
            raise AgentFailed("too many model calls")
        agent.answer = answer


def test_a_failure_is_said_once_and_logged(gym, run):
    async def work():
        t = await begin()
        fails(t)
        assert await t.say("where is it") == [phrases.FAILED]
        async with db.tx(gym) as c:
            [r] = await db.rows(c, "select detail from activity where kind = 'turn'")
        assert r["detail"]["failed"] == "general: too many model calls"
    run(work())


def test_a_failure_while_a_question_waits(gym, run):
    async def work():
        t = await begin()
        await t.say("T3 is not starting")
        fails(t)
        got = await t.say("where is the water")
        assert got[0] == phrases.RESEND and "Shall I" in got[1] and phrases.FAILED not in got
    run(work())


def test_a_failure_after_the_draft_was_made(gym, run):
    async def work():
        t = await begin()
        fails(t, after_tools=True)
        got = await t.say("T3 is not starting")
        assert got[0] == phrases.PARTLY and "Treadmill 3" in got[1]
    run(work())
