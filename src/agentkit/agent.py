"""One agent: a prompt and a few tools from its yaml file, and firm limits around the model."""
import asyncio
import json
import re
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Callable

import yaml
from fastmcp import Client, FastMCP
from langchain.agents import create_agent
from langchain.agents.middleware import AgentMiddleware, hook_config
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, SystemMessage
from langchain_core.tools import StructuredTool

from agentkit import patience
from agentkit.identity import Caller, current_caller

MODEL_CALLS = 4
SECONDS = 25
MENDS = 8                        # seconds for a second try at words that may not go out
PLAIN_CALL = re.compile(r"</?\s*(function|tool_call|tool_response|parameter)\b", re.IGNORECASE)
THINKING = re.compile(r"<think>.*?(</think>|\Z)", re.DOTALL)
SAY_IT = "Now answer the person in words, from what you have looked up."
USE_TOOLS = "Call a tool only through the tool interface. Never write a tool call as words."


class AgentFailed(Exception):
    """The agent has no answer. It never carries what people wrote."""


@dataclass(frozen=True)
class Manifest:
    name: str
    wants: str                   # `for` in the file: which messages are for this agent. The router reads it
    prompt: str
    tools: tuple[str, ...]
    skills: tuple[str, ...] = ()
    focus: tuple[str, ...] = ()  # the tool inputs that name what the talk is about
    model: str = ""              # which model thinks for this agent; empty: the usual one
    backup: str = ""             # who answers when that one is busy or stuck; empty: the same is asked again
    takes: tuple[str, ...] = ()  # "unsure": what nobody else claims. "danger": what may hurt somebody

    @classmethod
    def load(cls, path: Path) -> "Manifest":
        d = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
        return cls(d["name"], d["for"], d["prompt"].strip(), tuple(d["tools"]), tuple(d.get("skills", ())), tuple(d.get("focus", ())),
                   d.get("model", ""), d.get("backup", ""), tuple(d.get("takes", ())))


@dataclass(frozen=True)
class Fault:
    """Why an agent's words may not go out, and what it is told so that it can say it better."""
    what: str
    say: str


@dataclass(frozen=True)
class Answer:
    text: str = ""
    ended: bool = False          # a tool finished the work: the code speaks next, not the model
    pass_to: tuple[str, ...] = ()        # the other agents that should answer too
    focus: str = ""              # what the talk is about now, if a tool was asked about something
    tools: tuple[str, ...] = ()  # what this agent itself used: another's look-up proves nothing that this one says
    fault: str = ""              # what is still wrong with the text: it must not go out as it is
    mended: str = ""             # what was wrong with its first try


class Agent:
    def __init__(self, manifest: Manifest, registry: FastMCP, model: Callable[[str], BaseChatModel],
                 review: Callable[[str, tuple[str, ...], str], Fault | None] = lambda text, tools, known: None):
        """review(text, tools used, all it was told and shown): what is wrong with the words, if anything."""
        self.manifest, self.registry, self.model, self.review = manifest, registry, model, review
        self._prompt: str | None = None

    async def check(self) -> None:
        """Every tool and skill in the file must exist, or the app does not start."""
        there = {t.name for t in await self.registry.list_tools(run_middleware=False)}
        if missing := set(self.manifest.tools) - there:
            raise RuntimeError(f"agent {self.manifest.name}: no such tool: {', '.join(sorted(missing))}")
        parts = [self.manifest.prompt]
        async with Client(self.registry) as client:
            for skill in self.manifest.skills:
                [content, *_] = await client.read_resource(f"skill://{skill}/SKILL.md")
                parts.append(re.sub(r"\A---\n.*?\n---\n", "", content.text, flags=re.DOTALL).strip())
        self._prompt = "\n\n".join(parts)

    async def answer(self, me: Caller, messages: list[BaseMessage], done: tuple[str, ...] = ()) -> Answer:
        """Raises on any failure. A SystemMessage among the messages is added to the prompt. `done`: desks asked already."""
        if self._prompt is None:
            await self.check()
        prompt = "\n\n".join([self._prompt, *(m.text for m in messages if isinstance(m, SystemMessage))])
        talk = [m for m in messages if not isinstance(m, SystemMessage)]
        run = _Run(self.manifest, {self.manifest.name, *done}, self.model(self.manifest.backup) if self.manifest.backup else None)
        # Set before the client connects: the server's task copies the context at that moment.
        token = current_caller.set(replace(me, tools=frozenset(self.manifest.tools)))
        try:
            async with asyncio.timeout(SECONDS), Client(self.registry) as client:
                agent = create_agent(self.model(self.manifest.model), await run.toolbox(client), system_prompt=prompt, middleware=[run])
                done = await agent.ainvoke({"messages": talk})
                last = done["messages"][-1]
                text = last.text.strip() if isinstance(last, AIMessage) and not run.over else ""
                text, fault, mended = await self._mended(run, prompt, done["messages"][:-1], text, "\n".join(m.text for m in messages))
        finally:
            current_caller.reset(token)
        if run.over:
            return Answer("", True, tuple(run.pass_to), run.focus, tuple(run.used))
        return Answer(text, pass_to=tuple(run.pass_to), focus=run.focus, tools=tuple(run.used), fault=fault, mended=mended)

    async def _mended(self, run: "_Run", prompt: str, before: list, text: str, told: str) -> tuple[str, str, str]:
        """The words, what is wrong with them, and what was wrong at first. Words that may not go out get one more try, without tools."""
        known = "\n".join([told, *run.shown])
        wrong = self.review(text, tuple(run.used), known) if text else None
        if not wrong:
            return text, "", ""
        ask = [SystemMessage(f"{prompt}\n\nYou were about to say: \"{text}\"\nThat may not be said. {wrong.say} {SAY_IT}"), *before]
        try:
            async with asyncio.timeout(MENDS):
                said = await patience.soon(lambda: self.model(self.manifest.model).ainvoke(ask), lambda: (run.backup or self.model(self.manifest.model)).ainvoke(ask))
        except Exception:                                    # no time, or the model is busy: the first words are still held back
            return text, wrong.what, ""
        if not (better := run.clean(said.text)) or PLAIN_CALL.search(better):
            return text, wrong.what, ""
        still = self.review(better, tuple(run.used), known)
        return better, still.what if still else "", wrong.what


class _Run(AgentMiddleware):
    """The limits and the result of one answer."""

    def __init__(self, manifest: Manifest, taken: set[str], backup: BaseChatModel | None = None):
        super().__init__()
        self.backup = backup
        self.manifest, self.taken = manifest, taken          # taken: desks that are not to be asked (again)
        self.calls, self.wrote_plain, self.silent = 0, False, False
        self.ended, self.looked, self.pass_to, self.focus = False, False, [], ""
        self.used: list[str] = []
        self.shown: list[str] = []                           # what the tools returned
        self.passed, self.again, self.seen = set(), False, set()   # desks handed to; asked the same twice; look-ups made

    @property
    def over(self) -> bool:
        """Code speaks next. Not if something was looked up as well: that still has to be said."""
        return self.ended and not self.looked

    async def toolbox(self, client: Client) -> list[StructuredTool]:
        there = [t for t in await client.list_tools() if t.name in self.manifest.tools]
        return [self._tool(client, t) for t in there if self._schema(t)["properties"].get("to", {}).get("enum") != []]     # no desk left: no tool

    def _tool(self, client: Client, tool) -> StructuredTool:
        async def call(**inputs) -> str:
            asked = json.dumps([tool.name, inputs], sort_keys=True, default=str)
            if asked in self.seen or (tool.name == "desk_pass_on" and inputs.get("to") in self.passed):
                self.again = True                             # no more tools after this: it is going in circles
                return "You have done that already. Answer now."
            got = await client.call_tool(tool.name, inputs, raise_on_error=False)
            text = "\n".join(c.text for c in got.content if getattr(c, "text", None))
            self.shown.append(text)
            if got.is_error:
                if text.startswith("Error calling tool"):
                    raise AgentFailed(f"{tool.name} broke")      # ours to mend: the model must not talk around it
                return f"That did not work: {text}"
            self.used.append(tool.name)
            if (tool.meta or {}).get("topic", True):          # a search's words are a question, not a thing
                self.focus = next((str(inputs[f]) for f in self.manifest.focus if inputs.get(f)), self.focus)
            return self._note(tool.name, text, asked)
        return StructuredTool.from_function(coroutine=call, name=tool.name, description=tool.description or tool.name,
                                            args_schema=self._schema(tool))

    def _schema(self, tool) -> dict:
        schema = tool.model_dump(by_alias=True)["inputSchema"]         # its inputs. No desk is offered that was asked already
        if tool.name == "desk_pass_on" and "enum" in (to := schema["properties"]["to"]):     # one desk only has no list
            to["enum"] = [name for name in to["enum"] if name not in self.taken]
        return schema

    def _note(self, tool: str, text: str, asked: str) -> str:
        """A tool may end the run, and may name the agent that should go on. Gives what the model is to read."""
        try:
            said = json.loads(text)
        except ValueError:
            said = None
        if isinstance(said, dict) and isinstance(said.get("aside"), str):
            return said["aside"]                             # for the model only: it is no look-up to tell of
        if not (isinstance(said, dict) and said.get("ended") is True):
            self.looked = True
            self.seen.add(asked)                             # a draft may rightly be started twice; a look-up not
            return text
        self.ended = True
        if tool == "desk_pass_on":
            if (to := said.get("pass_to")) not in self.taken | self.passed:
                self.pass_to.append(to)
            self.passed.add(to)
            return "Handed over. Say nothing about that part. Answer only what you looked up yourself."
        return "They are now being asked to agree. Add no question. Answer only what else they asked."

    @hook_config(can_jump_to=["end"])
    async def abefore_model(self, state, runtime):
        return {"jump_to": "end"} if self.over else None

    async def awrap_model_call(self, request, handler):
        waits = iter(patience.WAITS)
        if self.again:
            request = request.override(tools=[])
        while True:
            self.calls += 1
            if self.calls > MODEL_CALLS:
                raise AgentFailed("too many model calls")
            if self.calls == MODEL_CALLS and self.looked and request.tools:      # the last one: say what was found, or that it is not known
                request = request.override(system_message=SystemMessage(f"{request.system_message.text}\n\n{SAY_IT}"), tools=[])
            try:
                other = request.override(model=self.backup) if self.backup else request
                response = await patience.soon(lambda: handler(request), lambda: handler(other))
            except Exception as e:
                if self.backup and request.model is not self.backup:      # busy, down or gone: each model has its own limit
                    request, self.calls = other, self.calls - 1
                    continue
                wait = next(waits, None) if patience.status(e) in patience.BUSY else None
                if wait is None:
                    raise
                self.calls -= 1                          # it was not answered, so it does not count
                await asyncio.sleep(wait)
                continue
            said = response.result[-1]
            text = THINKING.sub("", said.text).strip()
            if PLAIN_CALL.search(text):
                if not said.tool_calls:
                    if self.wrote_plain:
                        raise AgentFailed("a tool call written as words, twice")
                    self.wrote_plain = True
                    request = request.override(system_message=SystemMessage(f"{request.system_message.text}\n\n{USE_TOOLS}"))
                    continue
                text = ""
            text = self._without_tool_talk(text)
            if not text and not said.tool_calls and self.looked and not self.silent:      # it looked something up and said nothing
                self.silent = True
                request = request.override(system_message=SystemMessage(f"{request.system_message.text}\n\n{SAY_IT}"), tools=[])
                continue
            response.result[-1] = said.model_copy(update={"content": text})
            return response

    def clean(self, text: str) -> str:
        return self._without_tool_talk(THINKING.sub("", text).strip())

    def _without_tool_talk(self, text: str) -> str:
        """A sentence that names a tool is the model talking about its work: no person is to read it."""
        if not any(name in text for name in self.manifest.tools):
            return text
        parts = re.split(r"(?<=[.!?।)])\s+", text)
        return " ".join(p for p in parts if not any(name in p for name in self.manifest.tools))
