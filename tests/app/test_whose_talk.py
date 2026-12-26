"""What an agent is told of earlier talk: only what this person may know now, and the thing they really spoke of."""
import pytest
from test_signin import RAVI, browser, enter, phones  # noqa: F401
from test_steps import Talk

from agentkit import graph
from agentkit.messages import Inbound, Outbound
from agentkit.sarvam.scripted import ScriptedChat, ScriptedRouter
from agentkit.storage import db, inbox, outbox
from saathi.app import phrases, wiring

CHAT = [("cost", ("complaints_cost", {"machine": "T3"})), ("cover", ("cover_check", {"words": "hall ac"})), ("life", ("stats_life", {"machine": "T3"})),
        ("first aid", ("guidance_search", {"words": "first aid box"})), ("retire", ("desk_pass_on", {"to": "records"})), (".", "Fine.")]


async def begin():
    """Someone to talk to, and all that its model is given to read."""
    read = []

    class Reads(ScriptedChat):
        def _reply(self, messages):
            read.append("\n".join(m.text for m in messages))
            return super()._reply(messages)
    return Talk(await wiring.build(lambda: Reads(rules=CHAT), ScriptedRouter([(".", "general")]))), read


def test_who_is_staff_now_brings_no_prices_along(gym, phones, run):   # noqa: F811
    """Changed on the People page, as an owner does it."""
    async def work():
        t, read = await begin()
        async with browser() as b:
            assert (await enter(b, phones)).status_code == 200
            ravi = next(p for p in (await b.get("/api/team")).json()["people"] if p["name"] == "Ravi")

            async def rank(to):
                given = {"name": "Ravi", "language": "en", "rank": to, "number": None}
                assert (await b.post(f"/api/team/people/{ravi['id']}", json=given)).status_code == 200
            await rank("admin")
            t.send_to = f"whatsapp:{RAVI}"
            await say(t, "what did it cost")
            async with db.tx(gym) as c:
                await outbox.put(c, gym, "news", [Outbound(t.send_to, "The vendor asks Rs 4,321.")])
            read.clear()
            await say(t, "hello there")
            assert "92,000" in read[-1] and "4,321" in read[-1]          # an admin's talk goes on
            await rank("staff")
            read.clear()
            await say(t, "hello there")
            assert read and not [x for x in read if "Rs" in x]
    run(work())


async def say(t, text):
    await t.app.receive(Inbound(f"w{next(t.ids)}", t.send_to, "text", text))
    while await inbox.run_one(t.app.handle):
        pass


def test_the_topic_is_a_thing_and_never_a_search(gym, run):
    async def work():
        t, read = await begin()
        for text, about in (("cover", "hall ac"), ("first aid", "hall ac"), ("life", "T3"), ("cover", "hall ac"), ("cost", "T3")):
            await t.say(text, "suresh")
            read.clear()
            await t.say("hello there", "suresh")
            assert f"The talk was last about: {about}." in read[-1], text
    run(work())


@pytest.mark.parametrize("answers", [False, True])
def test_a_part_that_nobody_had_time_for_is_told(gym, run, monkeypatch, answers):
    async def work():
        t, _ = await begin()
        if answers:
            t.app.agents["general"].model = lambda name: ScriptedChat(rules=[(".", [("cover_check", {"words": "hall ac"}), ("desk_pass_on", {"to": "records"})])])
        monkeypatch.setattr(graph, "HAND_ON_WITHIN", -1)
        got = await t.say("retire it", "suresh")
        assert "Hall AC" in got[0] and got[1:] == [phrases.PARTLY] if answers else got == [phrases.FAILED]
        async with db.tx(gym) as c:
            [r] = await db.rows(c, "select detail from activity where kind = 'turn'")
        assert r["detail"]["failed"] == "no time left for records"
    run(work())
