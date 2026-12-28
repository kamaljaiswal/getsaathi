"""One agent with toy tools: its limits, and what may end it."""
import asyncio
import json

import pytest
from fastmcp import FastMCP
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_sarvam.chat_models import ChatSarvamError

from agentkit import agent as kit, patience
from agentkit.agent import Agent, AgentFailed, Fault, Manifest
from agentkit.identity import Caller, current_caller
from agentkit.mcp.policy import calls
from agentkit.mcp.server import aside, build
from agentkit.sarvam.scripted import ScriptedChat

ME = Caller(1, 1, "Ravi", "staff", "console:ravi")
ALL = ("toy_look", "toy_start", "toy_hint", "toy_broken", "desk_pass_on")


class Broken(Exception):
    pass


def registry(desks=None) -> FastMCP:
    from agentkit.module import Module
    toy, meta = FastMCP("toy", mask_error_details=True), {"roles": ["staff"], "kind": "read"}

    @toy.tool(meta=meta)
    def look(words: str) -> str:
        return f"{words} is by the door, asked by {current_caller.get().name}"

    @toy.tool(meta=meta)
    def start(words: str = "") -> str:
        return json.dumps({"ended": True})

    @toy.tool(meta=meta)
    def hint() -> str:
        return aside("use the other tool")

    @toy.tool(meta=meta)
    def broken() -> str:
        raise Broken("secret")

    @toy.tool(meta={"roles": ["manager"], "kind": "read"})
    def money() -> str:
        return "a lot"
    return build([Module("toy", "/nowhere", tools=toy)], desks or {"general": "questions"})


class Says(ScriptedChat):
    """Says the given things one after the other, and keeps what it was asked."""
    lines: list
    asked: list = []

    def bind_tools(self, tools, **kwargs):
        self.bound = super().bind_tools(tools).bound
        return self

    def _reply(self, messages):
        self.asked.append(messages)
        line = self.lines[min(len(self.asked), len(self.lines)) - 1]
        if isinstance(line, Exception):
            raise line
        return line if isinstance(line, AIMessage) else AIMessage(line)


def ask(model, text="where is T3", tools=ALL, before=()):
    a = Agent(Manifest("toy", "toys", "Be brief.", tools, focus=("words",)), registry(), lambda name: model)
    return asyncio.run(a.answer(ME, [*before, HumanMessage(text)]))


def says(*lines):
    return Says(rules=[], lines=list(lines), asked=[])


def busy(status):
    e = ChatSarvamError("no")
    e.__cause__ = type("Api", (Exception,), {"status_code": status})()
    return e


def test_a_tool_knows_who_asks_and_is_logged():
    async def work():
        seen = []
        calls.set(seen)
        a = Agent(Manifest("toy", "toys", "Be brief.", ALL, focus=("words",)), registry(), lambda name: ScriptedChat(rules=[("where", ("toy_look", {"words": "T3"}))]))
        return await a.answer(ME, [HumanMessage("where is T3")]), seen
    got, seen = asyncio.run(work())
    assert got.text == "T3 is by the door, asked by Ravi" and got.focus == "T3" and not got.ended
    assert [c["tool"] for c in seen] == ["toy_look"]


def test_it_stops_right_after_a_tool_that_ends():
    model = says(AIMessage("I have saved it", tool_calls=[{"name": "toy_start", "args": {}, "id": "1"}]), "never said")
    got = ask(model)
    assert got.ended and got.text == "" and got.pass_to == () and len(model.asked) == 1


def test_a_hint_for_the_model_is_no_reason_to_speak():
    """Else it told of things that were not agreed yet: "the warranty is being recorded"."""
    model = says(AIMessage("", tool_calls=[{"name": "toy_hint", "args": {}, "id": "1"}, {"name": "toy_start", "args": {}, "id": "2"}]), "it is being recorded")
    got = ask(model)
    assert got.ended and got.text == "" and len(model.asked) == 1
    alone = ask(says(AIMessage("", tool_calls=[{"name": "toy_hint", "args": {}, "id": "1"}]), "what else?"))
    assert not alone.ended and alone.text == "what else?"


def test_silence_after_a_look_up_is_asked_about_once():
    look = AIMessage("", tool_calls=[{"name": "toy_look", "args": {"words": "T3"}, "id": "1"}])
    model = says(look, "", "T3 is by the door")
    assert ask(model).text == "T3 is by the door" and len(model.asked) == 3
    model = says(look, "", "")
    assert ask(model).text == "" and len(model.asked) == 3                 # once only


def test_it_can_pass_on():
    got = ask(ScriptedChat(rules=[(".", ("desk_pass_on", {"to": "general"}))]))
    assert got.ended and got.pass_to == ("general",)


@pytest.mark.parametrize("done, offered", [((), {"general", "records"}), (("general",), {"records"}), (("general", "records"), None)])
def test_only_desks_that_were_not_asked_are_offered(done, offered):
    """With nobody left there is no tool: a model may refuse one whose list of desks is empty."""
    seen = {}

    class Keeps(Says):
        def bind_tools(self, tools, **kwargs):
            seen.update({t.name: t.args_schema for t in tools})
            return super().bind_tools(tools, **kwargs)
    model = Keeps(rules=[], lines=["hm"], asked=[])
    a = Agent(Manifest("toy", "toys", "Be brief.", ALL), registry({"toy": "toys", "general": "questions", "records": "new things"}), lambda name: model)
    assert asyncio.run(a.answer(ME, [HumanMessage("hello")], done)).text == "hm" and "toy_look" in seen
    assert (set(seen["desk_pass_on"]["properties"]["to"]["enum"]) if "desk_pass_on" in seen else None) == offered


def test_only_its_own_tools_and_only_for_the_role():
    model = says("hm")
    ask(model, tools=("toy_look", "toy_money"))
    assert model.bound == {"toy_look"}


def test_at_most_four_model_calls():
    model = says(AIMessage("", tool_calls=[{"name": "toy_look", "args": {"words": "T3"}, "id": "1"}]))
    with pytest.raises(AgentFailed):
        ask(model)
    assert len(model.asked) == 4


@pytest.mark.parametrize("plain", ["<function=toy_look>{}</function>", "Sure.\n<tool_call>{\"name\": \"toy_look\"}</tool_call>"])
def test_a_tool_call_written_as_words_is_asked_again_once(plain):
    model = says(plain, "By the door.")
    assert ask(model).text == "By the door."
    assert plain not in str(model.asked[1])
    with pytest.raises(AgentFailed):
        ask(says(plain))


def test_it_tries_again_only_when_the_service_is_busy(monkeypatch):
    real = asyncio.sleep
    monkeypatch.setattr(kit.asyncio, "sleep", lambda s: real(0))
    assert ask(says(busy(429), "Here.")).text == "Here."
    assert ask(says(busy(503), "Here.")).text == "Here."
    model = says(busy(400), "Here.")
    with pytest.raises(ChatSarvamError):
        ask(model)
    assert len(model.asked) == 1


def test_a_broken_tool_fails_the_answer_and_hides_why():
    with pytest.raises(AgentFailed) as e:
        ask(ScriptedChat(rules=[(".", ("toy_broken", {}))]))
    assert "secret" not in str(e.value)


def test_wrong_inputs_go_back_to_the_model():
    model = says(AIMessage("", tool_calls=[{"name": "toy_look", "args": {}, "id": "1"}]), "Which one?")
    assert ask(model).text == "Which one?"


def test_it_does_not_wait_for_ever(monkeypatch):
    class Slow(ScriptedChat):
        async def _agenerate(self, *a, **k):
            await asyncio.sleep(5)
    monkeypatch.setattr(kit, "SECONDS", 0.2)
    with pytest.raises(TimeoutError):
        ask(Slow(rules=[]))


def test_the_header_joins_the_prompt():
    model = says("ok")
    ask(model, before=[SystemMessage("Reply in Kannada.")])
    system, *rest = model.asked[0]
    assert "Be brief." in system.text and "Kannada" in system.text and len(rest) == 1


def test_a_missing_tool_stops_the_start():
    with pytest.raises(RuntimeError, match="toy_nothing"):
        asyncio.run(Agent(Manifest("toy", "toys", "x", ("toy_nothing",)), registry(), None).check())


def test_the_router_asks_once_and_never_breaks(monkeypatch):
    import httpx

    from agentkit.sarvam.router import Decisions, best
    asked, real = [], httpx.AsyncClient

    def router(reply):
        def serve(request):
            asked.append(json.loads(request.content) | {"key": request.headers.get("api-subscription-key")})
            return reply
        monkeypatch.setattr(httpx, "AsyncClient", lambda **k: real(transport=httpx.MockTransport(serve), **k))
        return asyncio.run(Decisions().decide("T3 broke", {"wants": {"service": "broken things"}, "danger": {"danger": "fire", "none": "else"}}))
    monkeypatch.setenv("SARVAM_API_KEY", "test-key")
    good = {"answers": {"wants": {"probabilities": {"service": 0.93, "made up": 1}}, "danger": {"probabilities": {"danger": 0.1, "none": 0.9}}}}
    assert router(httpx.Response(200, json=good)) == {"wants": {"service": 0.93}, "danger": {"danger": 0.1, "none": 0.9}}
    assert best({"a": 0.2, "b": 0.8}) == ("b", 0.8) and best({}) == ("unknown", 0.0)
    assert asked[0]["key"] == "test-key" and asked[0]["model"] == "sarvam-prism" and asked[0]["state"] == "T3 broke"
    assert asked[0]["questions"]["wants"]["criteria"] == {"service": "broken things"}
    assert router(httpx.Response(500)) == router(httpx.Response(200, json={"answers": {}})) == {"wants": {}, "danger": {}}
    monkeypatch.delenv("SARVAM_API_KEY")
    assert router(httpx.Response(200, json=good)) == {"wants": {}, "danger": {}}


def test_handing_over_again_and_again_is_stopped():
    look = {"name": "toy_look", "args": {"words": "T2"}, "id": "a"}
    over = {"name": "desk_pass_on", "args": {"to": "general"}, "id": "b"}
    again = AIMessage("", tool_calls=[look, over])
    model = says(again, again, "T2 is by the door.")
    calls.set(seen := [])
    got = ask(model)
    assert got.text == "T2 is by the door." and len(model.asked) == 3
    assert [c["tool"] for c in seen].count("toy_look") == 1 and [c["tool"] for c in seen].count("desk_pass_on") == 1


def test_a_sentence_that_names_a_tool_is_not_sent():
    got = ask(says('(I used the tool "desk_pass_on" with input: "general") T3 is by the door.'))
    assert got.text == "T3 is by the door."


def test_a_stuck_call_is_asked_again(monkeypatch):
    monkeypatch.setattr(patience, "SLOW", 0.05)

    async def work(*waits):
        asked, stopped = [], []

        async def ask():
            n = len(asked)
            asked.append(n)
            try:
                await asyncio.sleep(abs(waits[n]))
            except asyncio.CancelledError:
                stopped.append(n)
                raise
            if waits[n] < 0:
                raise ValueError(n)
            return n
        try:
            return await patience.soon(ask, ask), asked, stopped
        except ValueError as e:
            await asyncio.sleep(0)
            return e.args[0], asked, stopped
        finally:
            await asyncio.sleep(0.01)
    assert asyncio.run(work(0)) == (0, [0], [])                      # quick: asked once
    assert asyncio.run(work(5, 0.01)) == (1, [0, 1], [0])            # stuck: the second answers, the first is stopped
    assert asyncio.run(work(0.1, 5)) == (0, [0, 1], [1])             # slow but first
    assert asyncio.run(work(0.1, -0.01)) == (0, [0, 1], [])          # the second fails: the first still counts
    assert asyncio.run(work(-0.01)) == (0, [0], [])                  # a plain failure is told at once
    assert asyncio.run(work(-0.1, -0.1))[1] == [0, 1]                # both fail


def test_a_backup_answers_when_the_first_is_busy_or_stuck(monkeypatch):
    monkeypatch.setattr(patience, "WAITS", (0, 0, 0))
    monkeypatch.setattr(patience, "SLOW", 0.05)

    class Stuck(Says):
        async def _agenerate(self, *args, **kwargs):
            await asyncio.sleep(5)

    def with_backup(first, second):
        m = Manifest("toy", "toys", "Be brief.", ALL, model="big", backup="other")
        return asyncio.run(Agent(m, registry(), lambda name: {"big": first, "other": second}[name]).answer(ME, [HumanMessage("where is T3")]))
    first, second = says(busy(429)), says("From the other.")
    assert with_backup(first, second).text == "From the other." and len(first.asked) == 1      # at once, no waiting
    assert with_backup(Stuck(rules=[], lines=["never"], asked=[]), says("From the other.")).text == "From the other."
    first, second = says("Here."), says("never")
    assert with_backup(first, second).text == "Here." and not second.asked
    second = says(busy(429), "At last.")                 # both are busy: the backup is asked again after a rest
    assert with_backup(says(busy(503)), second).text == "At last." and len(second.asked) == 2
    assert with_backup(says(ValueError("no such model")), says("From the other.")).text == "From the other."


def test_two_desks_can_be_handed_a_part():
    over = [{"name": "desk_pass_on", "args": {"to": to}, "id": to} for to in ("general", "records")]
    for steps in ([AIMessage("", tool_calls=over)],                                                   # at once, or one after the other
                  [AIMessage("", tool_calls=[{"name": "toy_look", "args": {"words": "T2"}, "id": "a"}, over[0]]), AIMessage("", tool_calls=over[1:]), "Done."]):
        a = Agent(Manifest("toy", "toys", "Be brief.", ALL), registry({"general": "questions", "records": "new things"}), lambda name, m=says(*steps): m)
        assert set(asyncio.run(a.answer(ME, [HumanMessage("three things")])).pass_to) == {"general", "records"}


LOOK = AIMessage("", tool_calls=[{"name": "toy_look", "args": {"words": "T3"}, "id": "1"}])


def reviewed(model, review):
    a = Agent(Manifest("toy", "toys", "Be brief.", ALL, focus=("words",)), registry(), lambda name: model, review)
    return asyncio.run(a.answer(ME, [SystemMessage("Reply in English."), HumanMessage("where is T3")]))


def no_nine(text, tools, known):
    assert tools == ("toy_look",) and "Reply in English." in known and "where is T3" in known and "T3 is by the door" in known
    return Fault("a nine", "Leave the nine out.") if "9" in text else None


def test_words_that_may_not_go_out_get_one_more_try():
    model = says(LOOK, "T3 has 9 faults", "T3 is by the door")
    got = reviewed(model, no_nine)
    assert (got.text, got.fault, got.mended, got.tools) == ("T3 is by the door", "", "a nine", ("toy_look",)) and len(model.asked) == 3
    assert "Leave the nine out." in model.asked[-1][0].text and "T3 has 9 faults" in model.asked[-1][0].text
    assert all("9 faults" not in m.text for m in model.asked[-1][1:])


@pytest.mark.parametrize("second", ["still 9", "", '<function=toy_look>{"words": "T3"}</function>', ValueError("down")])
def test_a_second_try_that_is_no_better_is_not_tried_again(second):
    model = says(LOOK, "T3 has 9 faults", second)
    got = reviewed(model, no_nine)
    assert got.fault == "a nine" and "9" in got.text and len(model.asked) <= 4


def test_good_words_cost_no_second_call():
    model = says(LOOK, "T3 is by the door")
    got = reviewed(model, no_nine)
    assert got.fault == got.mended == "" and len(model.asked) == 2


def test_a_second_try_that_takes_too_long_leaves_the_fault(monkeypatch):
    monkeypatch.setattr(kit, "MENDS", 0.05)

    async def slow(ask, again):
        await asyncio.sleep(1)
    model, real = says(LOOK, "T3 has 9 faults", "better"), patience.soon

    async def soon(ask, again):
        return await (real if len(model.asked) < 2 else slow)(ask, again)
    monkeypatch.setattr(patience, "soon", soon)
    assert reviewed(model, no_nine).fault == "a nine"
