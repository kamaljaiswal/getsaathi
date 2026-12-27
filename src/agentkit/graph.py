"""The path of one message: guard, load, settle, route, an agent, reply. What the steps do is the app's business.

Kept between messages: the last things said, what the talk is about, and whose talk it is. Everything else about a message is in its
Turn, which is never stored. Nothing waits inside the graph: an open question is a draft in the database.
"""
import hashlib
import logging
import time
from dataclasses import dataclass, field
from typing import Annotated, Any, Protocol, TypedDict

from langchain_core.messages import AIMessage, AnyMessage, HumanMessage, RemoveMessage, SystemMessage
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import REMOVE_ALL_MESSAGES, add_messages
from langgraph.runtime import Runtime

from agentkit.agent import Agent, AgentFailed, Answer
from agentkit.identity import Caller
from agentkit.messages import Inbound, Outbound
from agentkit.patience import status

KEEP = 20
HAND_ON_WITHIN = 20          # seconds: after this no further agent is asked, so a person does not wait for ever
FOCUS_LASTS = 60 * 60        # seconds: after this "it" is more likely something else
log = logging.getLogger("agentkit")


class State(TypedDict, total=False):
    messages: Annotated[list[AnyMessage], add_messages]
    focus: str
    focus_at: float
    whose: str


@dataclass
class Turn:
    """One message being answered."""
    me: Caller
    message: Inbound
    out: list[Outbound] = field(default_factory=list)    # still to be sent
    told: list[str] = field(default_factory=list)        # already on its way to this person, by another road
    facts: list[str] = field(default_factory=list)
    ready: list = field(default_factory=list)        # answers written beforehand, which may be sent as they are
    named: set[str] = field(default_factory=set)      # what they name that is on record
    news: list[str] = field(default_factory=list)     # what others' doings brought them lately
    draft: Any = None
    written: str = ""     # an answer written beforehand, sent as it is
    hidden: dict[str, str] = field(default_factory=dict)     # what they may read and no model may: remembered as something else
    done: bool = False           # no agent is needed
    settled: bool = False        # everything is on its way already: `reply` adds nothing
    label: str = ""
    score: float = 0.0
    likely: dict = field(default_factory=dict)       # what the router said, asked once
    path: list[str] = field(default_factory=list)
    answers: list[Answer] = field(default_factory=list)      # one from each agent that was asked
    desks: list[str] = field(default_factory=list)          # the agents asked: none is asked twice
    waiting: list[str] = field(default_factory=list)        # agents that were handed a part and are still to be asked
    failed: str = ""             # which agent could not answer, and why; never what anybody wrote
    blocked: str = ""            # which rule kept an agent's words back; never the words
    corrects: bool = False       # it says that the open draft is wrong
    next: str | None = None      # the agent to ask now
    began: float = field(default_factory=time.monotonic)


class Steps(Protocol):
    async def guard(self, turn: Turn) -> bool:
        """Warn of danger. True: the message is answered."""

    async def load(self, turn: Turn) -> None:
        """What we know: the open draft, a few facts."""

    async def settle(self, turn: Turn) -> bool:
        """An answer to the open draft? True: the message is answered."""

    async def route(self, turn: Turn) -> str | None:
        """The agent's name, or None if the message is answered."""

    def header(self, turn: Turn, focus: str) -> str:
        """One line for the agent."""

    async def reply(self, turn: Turn) -> None:
        """Turn the agent's answer into messages."""


def build(steps: Steps, agents: dict[str, Agent], memory):
    """The compiled graph. Run it with `run`."""
    graph = StateGraph(State, context_schema=Turn)

    async def guard(state: State, runtime: Runtime[Turn]) -> dict:
        turn = runtime.context
        turn.path.append("guard")
        turn.done = await steps.guard(turn)
        if state.get("whose") == (whose := _whose(turn.me)):
            return {}
        return {"whose": whose, "focus": "", "messages": [RemoveMessage(id=REMOVE_ALL_MESSAGES)]}

    async def load(state: State, runtime: Runtime[Turn]) -> dict:
        runtime.context.path.append("load")
        await steps.load(runtime.context)
        return {}

    async def settle(state: State, runtime: Runtime[Turn]) -> dict:
        turn = runtime.context
        turn.path.append("settle")
        turn.done = turn.done or await steps.settle(turn)
        return {}

    async def route(state: State, runtime: Runtime[Turn]) -> dict:
        turn = runtime.context
        turn.path.append("route")
        turn.next = await steps.route(turn)
        return {}

    def node(name: str):
        async def ask(state: State, runtime: Runtime[Turn]) -> dict:
            turn = runtime.context
            turn.path.append(name)
            turn.next = None
            past = list(state.get("messages", []))
            while past and not isinstance(past[0], HumanMessage):
                past.pop(0)
            header = SystemMessage(steps.header(turn, state.get("focus", "") if time.time() - state.get("focus_at", 0) < FOCUS_LASTS else ""))
            done, turn.desks = (*turn.desks, *turn.waiting), [*turn.desks, name]
            answer = Answer()
            try:
                answer = await agents[name].answer(turn.me, [header, *past, HumanMessage(turn.message.text)], done)
            except Exception as e:                       # its words may hold the person's: only the kind is logged
                why = str(e) if isinstance(e, AgentFailed) else f"{type(e).__name__} {status(e) or ''}".strip()
                log.warning("agent %s failed: %s", name, why)
                _failed(turn, f"{name}: {why}")
            else:
                turn.answers.append(answer)
            turn.waiting += [to for to in dict.fromkeys(answer.pass_to) if to in agents and to not in (*turn.desks, *turn.waiting)]
            if turn.waiting and time.monotonic() - turn.began < HAND_ON_WITHIN:
                turn.next = turn.waiting.pop(0)
            elif turn.waiting:                           # the person must hear that a part was left out
                _failed(turn, f"no time left for {', '.join(turn.waiting)}")
            return {"focus": answer.focus, "focus_at": time.time()} if answer.focus else {}
        return ask

    async def reply(state: State, runtime: Runtime[Turn]) -> dict:
        turn = runtime.context
        turn.path.append("reply")
        if not turn.settled:
            await steps.reply(turn)
        return {"messages": _remember(state.get("messages", []), turn)}

    def after_settle(state: State, runtime: Runtime[Turn]) -> str:
        return "reply" if runtime.context.done else "route"

    def onward(state: State, runtime: Runtime[Turn]) -> str:
        return runtime.context.next or "reply"

    for step in (guard, load, settle, route, reply):
        graph.add_node(step.__name__, step)
    ways = [*agents, "reply"]
    graph.add_edge(START, "guard")
    graph.add_edge("guard", "load")
    graph.add_edge("load", "settle")
    graph.add_conditional_edges("settle", after_settle, ["route", "reply"])
    graph.add_conditional_edges("route", onward, ways)
    for name in agents:
        graph.add_node(name, node(name))
        graph.add_conditional_edges(name, onward, ways)
    graph.add_edge("reply", END)
    return graph.compile(checkpointer=memory)


async def run(graph, thread: str, turn: Turn) -> list[Outbound]:
    """One message, from start to end. The state is saved once, when it is over."""
    await graph.ainvoke({"messages": []}, {"configurable": {"thread_id": thread}}, context=turn, durability="exit")
    return turn.out


def _whose(me: Caller) -> str:
    """An admin's talk holds what staff may not see, and a number may go to somebody else: then the talk starts afresh."""
    return f"{me.role}:{hashlib.sha256(me.address.encode()).hexdigest()[:16]}"


def _failed(turn: Turn, why: str) -> None:
    turn.failed = f"{turn.failed}; {why}" if turn.failed else why


def _remember(before: list[AnyMessage], turn: Turn) -> list:
    """What was said, and what to forget. Only words people saw: no tool call, no header."""
    m = turn.message
    said = m.text.partition(":")[0] if m.kind == "tap" else m.text
    heard = "\n".join([*turn.told, *(o.text for o in turn.out if o.to == turn.me.address)])
    for secret, instead in turn.hidden.items():
        heard = heard.replace(secret, instead)
    new = [HumanMessage(said, id=f"{m.id}:said")] if said.strip() else []
    if heard:
        new.append(AIMessage(heard, id=f"{m.id}:heard"))
    return [*new, *(RemoveMessage(id=old.id) for old in add_messages(before, new)[:-KEEP])]
