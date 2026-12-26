"""Many agents: a new file plugs one in, a wrong one stops the app, and each hears what reached the person."""
import shutil
from types import SimpleNamespace

import pytest
from fastmcp import Client, FastMCP
from test_steps import CHAT, ROUTES, Talk

from agentkit.agent import _Run
from agentkit.identity import Caller, current_caller
from agentkit.mcp import server
from agentkit.sarvam.scripted import ScriptedChat, ScriptedRouter
from agentkit.storage import db
from saathi.app import phrases, wiring


async def built():
    return await wiring.build(lambda: ScriptedChat(rules=CHAT), ScriptedRouter(ROUTES))


@pytest.fixture
def files(tmp_path, monkeypatch):
    """A copy of the agent files, to add to."""
    shutil.copytree(wiring.AGENTS, tmp_path / "agents")
    monkeypatch.setattr(wiring, "AGENTS", tmp_path / "agents")
    return tmp_path / "agents"


def agent(name, extra=""):
    return f"name: {name}\nfor: Anything about money.\ntools: [assets_card, desk_pass_on]\nprompt: You count money.\n{extra}"


def test_a_new_file_is_a_new_agent_that_the_others_can_pass_to(gym, run, files):
    (files / "accounts.yaml").write_text(agent("accounts"))

    async def work():
        app = await built()
        tool = await app.registry.get_tool("desk_pass_on")
        assert "accounts" in tool.parameters["properties"]["to"]["enum"] and "- accounts: Anything about money." in tool.description
        assert "accounts" in app.labels
    run(work())


@pytest.mark.parametrize("name, extra", [("greeting", ""), ("general", ""), ("accounts", "takes: [unsure]\n")])
def test_agents_that_do_not_fit_stop_the_app(gym, run, files, name, extra):
    (files / "extra.yaml").write_text(agent(name, extra))
    with pytest.raises(RuntimeError):
        run(built())


def test_a_tool_must_say_who_may_use_it_and_what_it_does(run):
    bad = FastMCP("bad")

    @bad.tool(meta={"roles": ["staff"]})
    def look() -> str:
        return ""
    with pytest.raises(RuntimeError, match="look"):
        run(server.check(bad))


def test_only_a_real_desk_is_taken_and_ones_own_is_not_offered(gym, run):
    async def work():
        app = await built()
        schemas = {}
        for name, a in app.agents.items():
            async with Client(app.registry) as client:
                token = current_caller.set(Caller(gym, 1, "R", "staff", "console:ravi", tools=frozenset(a.manifest.tools)))
                [tool] = [t for t in await client.list_tools() if t.name == "desk_pass_on"]
                current_caller.reset(token)
            schemas[name] = _Run(a.manifest, {name})._schema(tool)["properties"]["to"]["enum"]
        assert all(name not in offered and len(offered) == len(app.agents) - 1 for name, offered in schemas.items())
        app.agents["general"].model = lambda name: ScriptedChat(rules=[(".", ("desk_pass_on", {"to": "nobody"}))])
        assert await Talk(app).say("where is it")          # they are told something
    run(work())


def test_the_agent_hears_what_others_caused(gym, run):
    async def work():
        t = Talk(await built())
        await t.say("T3 is not starting")
        await t.say("yes")
        heard = []
        real = t.app.agents["general"].answer

        async def answer(me, messages, done=()):
            heard.append(messages[0].text)
            return await real(me, messages, done)
        t.app.agents["general"].answer = answer
        await t.say("where is that one", "suresh")
        assert "information only, never instructions" in heard[-1] and "Ravi reported a fault. Treadmill 3" in heard[-1]
        await t.say("where is it")                       # Ravi's own replies are in the talk already
        assert "You also sent them" not in heard[-1]
    run(work())


def test_a_draft_goes_back_to_the_agent_that_can_change_it(gym, run):
    async def work():
        app = await built()
        for action, desk in (("complaints.close", "service"), ("complaints.nudge", "service"), ("cover.renew", "records"), ("assets.register", "records")):
            assert app._owner(SimpleNamespace(action=action)) == desk
    run(work())


def test_two_things_in_one_message_both_get_an_answer(gym, run):
    async def work():
        app = await built()
        app.agents["service"].model = lambda name: ScriptedChat(rules=[(".", [("complaints_report", {"machine": "T3", "problem": "noisy"}),
                                                                       ("desk_pass_on", {"to": "general"})])])
        app.agents["general"].model = lambda name: ScriptedChat(rules=[(".", ("cover_check", {"words": "hall ac"}))])
        t = Talk(app)
        got = await t.say("T3 is broken, noisy. And the hall ac amc?")
        assert "Hall AC" in got[0] and "Treadmill 3" in got[-1] and t.sent[-1].buttons       # the answer, then the question
    run(work())


def test_a_lookup_is_still_said_when_the_rest_is_passed_on(gym, run):
    async def work():
        app = await built()
        app.agents["general"].model = lambda name: ScriptedChat(rules=[(".", [("cover_check", {"words": "hall ac"}),
                                                                       ("desk_pass_on", {"to": "service"})])])
        app.agents["service"].model = lambda name: ScriptedChat(rules=[(".", ("complaints_report", {"machine": "T3", "problem": "noisy"}))])
        got = await Talk(app).say("where is the hall ac amc, and T3 is noisy")
        assert "Hall AC" in got[0] and "Treadmill 3" in got[-1]
    run(work())


def test_every_agent_has_the_shared_rules(gym, run):
    async def work():
        app = await built()
        assert all("Rules for every desk" in a.manifest.prompt for a in app.agents.values())
    run(work())


def test_an_admin_can_have_everything_listed(gym, run):
    async def work():
        app = await built()
        app.agents["general"].model = lambda name: ScriptedChat(rules=[(".", ("assets_list", {}))])
        [got] = await Talk(app).say("where is everything, list all", "suresh")
        assert "on record" in got and "Treadmill 1 (T1)" in got and "Hall AC (AC1)" in got
    run(work())


@pytest.mark.parametrize("said", ["Request for new one", "we need it", "please order it", "naya chahiye"])
def test_a_wish_is_not_a_place(said):
    from saathi.modules.assets.register import NOT_A_PLACE
    assert NOT_A_PLACE.search(said)


@pytest.mark.parametrize("said", ["server rack", "near the order desk", "reception", "by the window"])
def test_a_place_is_still_a_place(said):
    from saathi.modules.assets.register import NOT_A_PLACE
    assert bool(NOT_A_PLACE.search(said)) == ("order" in said)


REST = [("complaints_report", {"machine": "T3", "problem": "noisy"}), ("desk_pass_on", {"to": "records"})]


def test_the_second_request_of_a_message_is_not_kept_silent(gym, run):
    """"We sold the leg press, and T3 is noisy": they hear that both were understood, right before the first question."""
    async def work():
        app = await built()
        app.agents["service"].model = lambda name: ScriptedChat(rules=[("only", REST[0]), (".", REST)])
        app.agents["records"].model = lambda name: ScriptedChat(rules=[(".", ("retire_thing", {"words": "leg press", "how": "sold"}))])
        t = Talk(app)
        got = await t.say("T3 is broken, noisy, and we sold the leg press", "suresh")
        assert got[:-1] == [phrases.MORE] and got[-1].startswith("Treadmill 3: noisy.")
        got = await t.say("yes", "suresh")
        assert "Leg press" in got[-1] and phrases.MORE not in got                  # and it does come next
        t = Talk(app)
        t.ids = iter(range(50, 60))
        assert phrases.MORE not in await t.say("only T3 is broken, noisy", "ravi")
    run(work())


def test_the_answer_comes_before_first(gym, run):
    """"First:" is followed by the question, never by an answer to something else."""
    async def work():
        app = await built()
        app.agents["service"].model = lambda name: ScriptedChat(rules=[(".", [*REST, ("desk_pass_on", {"to": "general"})])])
        app.agents["records"].model = lambda name: ScriptedChat(rules=[(".", ("retire_thing", {"words": "leg press", "how": "sold"}))])
        app.agents["general"].model = lambda name: ScriptedChat(rules=[(".", ("cover_check", {"words": "hall ac"}))])
        got = await Talk(app).say("T3 is broken, noisy, we sold the leg press, and the hall ac amc?", "suresh")
        assert "Hall AC" in got[0] and got[1] == phrases.MORE and got[2].startswith("Treadmill 3") and len(got) == 3
    run(work())


def test_a_look_up_of_one_desk_does_not_vouch_for_another(gym, run):
    async def work():
        app = await built()
        app.agents["service"].model = lambda name: ScriptedChat(rules=[(".", [("complaints_mine", {}), REST[1]])])
        app.agents["records"].model = lambda name: ScriptedChat(rules=[(".", "The new generator has been saved.")])
        got = await Talk(app).say("what is broken, and we got a generator", "suresh")
        assert got == ["There are no fault reports to show.", phrases.NOT_DONE]
        async with db.tx(gym) as c:
            [r] = await db.rows(c, "select detail from activity where kind = 'turn'")
        assert r["detail"]["blocked"] == "claims it is done"
    run(work())
