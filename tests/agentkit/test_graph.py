"""The order of the steps and what is remembered, with toy steps and toy agents."""
import asyncio
from dataclasses import replace

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langgraph.checkpoint.memory import InMemorySaver

from agentkit import graph as kit
from agentkit.agent import Answer
from agentkit.graph import Turn
from agentkit.identity import Caller
from agentkit.messages import Inbound, Outbound

ME = Caller(1, 1, "Ravi", "staff", "console:ravi")


class Steps:
    def __init__(self, to="a", settled=False):
        self.to, self.settled = to, settled

    async def guard(self, turn):
        return False

    async def load(self, turn):
        pass

    async def settle(self, turn):
        turn.settled = self.settled
        return self.settled

    async def route(self, turn):
        return self.to

    def header(self, turn, focus):
        return f"focus={focus}"

    async def reply(self, turn):
        turn.out.append(Outbound(turn.me.address, "sorry" if turn.failed else (turn.answers[-1].text if turn.answers else "nothing")))


class Toy:
    def __init__(self, answer):
        self.gives, self.asked = answer, []

    async def answer(self, me, messages, done=()):
        self.asked.append(messages)
        if isinstance(self.gives, Exception):
            raise self.gives
        return self.gives


def play(steps, agents, *texts):
    async def work():
        g, turns = kit.build(steps, agents, InMemorySaver()), []
        for n, text in enumerate(texts):
            turns.append(Turn(ME, Inbound(f"m{n}", ME.address, "text", text)))
            await kit.run(g, "1:1", turns[-1])
        state = await g.aget_state({"configurable": {"thread_id": "1:1"}})
        return turns, state.values
    return asyncio.run(work())


def test_the_path_and_the_memory():
    a = Toy(Answer("hello", focus="T3"))
    turns, state = play(Steps(), {"a": a, "b": Toy(Answer())}, "one", "two")
    assert turns[0].path == ["guard", "load", "settle", "route", "a", "reply"]
    assert [m.text for m in state["messages"]] == ["one", "hello", "two", "hello"] and state["focus"] == "T3"
    header, *talk = a.asked[1]
    assert isinstance(header, SystemMessage) and header.text == "focus=T3" and [m.text for m in talk] == ["one", "hello", "two"]
    assert set(state) == {"messages", "focus", "focus_at", "whose"}


def test_a_settled_message_asks_no_agent():
    a = Toy(Answer("hello"))
    [turn], state = play(Steps(settled=True), {"a": a}, "yes")
    assert turn.path == ["guard", "load", "settle", "reply"] and not turn.out and not a.asked
    assert [m.text for m in state["messages"]] == ["yes"]


def test_it_is_handed_over_once_at_most():
    a, b = Toy(Answer("", True, ("b",))), Toy(Answer("", True, ("a",)))
    [turn], _ = play(Steps(), {"a": a, "b": b}, "one")
    assert turn.path[-3:] == ["a", "b", "reply"] and len(a.asked) == len(b.asked) == 1


def test_no_further_agent_is_asked_late(monkeypatch):
    monkeypatch.setattr(kit, "HAND_ON_WITHIN", 0)
    b = Toy(Answer("late"))
    [turn], _ = play(Steps(), {"a": Toy(Answer("first", pass_to=("b",))), "b": b}, "one")
    assert turn.path[-2:] == ["a", "reply"] and not b.asked and turn.failed == "no time left for b"


def test_an_unknown_desk_is_not_a_way():
    [turn], _ = play(Steps(), {"a": Toy(Answer("", True, ("nowhere",)))}, "one")
    assert turn.path[-2:] == ["a", "reply"]


def test_no_agent_goes_straight_to_the_reply():
    [turn], _ = play(Steps(to=None), {"a": Toy(Answer())}, "one")
    assert turn.path[-2:] == ["route", "reply"] and turn.out[0].text == "nothing"


def test_a_failed_agent_is_told_to_the_reply(caplog):
    [turn], _ = play(Steps(), {"a": Toy(ValueError("private words"))}, "one")
    assert turn.failed and turn.out[0].text == "sorry" and "private words" not in caplog.text


def test_only_the_last_twenty_are_kept():
    a = Toy(Answer("hello"))
    _, state = play(Steps(), {"a": a}, *(f"n{i}" for i in range(15)))
    assert len(state["messages"]) == 20 and state["messages"][-2].text == "n14"
    assert isinstance(a.asked[-1][1], HumanMessage) and not isinstance(a.asked[-1][-1], AIMessage)


def test_every_desk_that_was_handed_a_part_is_asked():
    a, b, c = Toy(Answer("", True, ("b", "c"))), Toy(Answer("one", pass_to=("c", "a"))), Toy(Answer("two"))
    [turn], _ = play(Steps(), {"a": a, "b": b, "c": c}, "one")
    assert turn.path[-4:] == ["a", "b", "c", "reply"] and len(c.asked) == 1 and not turn.failed


def test_a_failed_desk_does_not_keep_the_next_from_its_part():
    b, c = Toy(ValueError()), Toy(Answer("two"))
    [turn], _ = play(Steps(), {"a": Toy(Answer("", True, ("b", "c"))), "b": b, "c": c}, "one")
    assert turn.path[-4:] == ["a", "b", "c", "reply"] and turn.failed.startswith("b: ") and turn.answers[-1].text == "two"


def test_the_topic_is_forgotten_after_a_while(monkeypatch):
    a = Toy(Answer("hello", focus="T3"))
    monkeypatch.setattr(kit, "FOCUS_LASTS", 0)
    play(Steps(), {"a": a}, "one", "two")
    assert a.asked[1][0].text == "focus=" and len(a.asked[1]) == 4      # what was said stays


def test_another_role_or_number_starts_the_talk_afresh():
    async def work(changed):
        a = Toy(Answer("a price", focus="T3"))
        g = kit.build(Steps(), {"a": a}, InMemorySaver())
        for n, me in enumerate((replace(ME, role="manager"), changed, changed)):
            await kit.run(g, "1:1", Turn(me, Inbound(f"m{n}", me.address, "text", f"n{n}")))
        state = (await g.aget_state({"configurable": {"thread_id": "1:1"}})).values
        return [[m.text for m in x] for x in a.asked], state
    for changed in (ME, replace(ME, role="manager", address="console:meena")):
        asked, state = asyncio.run(work(changed))
        assert asked[1] == ["focus=", "n1"] and asked[2] == ["focus=T3", "n1", "a price", "n2"]
        assert "meena" not in state["whose"] and [m.text for m in state["messages"]] == ["n1", "a price", "n2", "a price"]
