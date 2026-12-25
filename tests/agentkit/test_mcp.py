"""The MCP server and its policy, with a toy module: no database, no business."""
import asyncio
import json
from contextlib import contextmanager
from dataclasses import replace

import pytest
from fastmcp import Client, FastMCP
from fastmcp.dependencies import Depends
from fastmcp.exceptions import ToolError

from agentkit.identity import Caller, caller, current_caller
from agentkit.mcp import policy, server
from agentkit.module import Module

RAVI = Caller(1, 7, "Ravi", "staff", "console:ravi", tools=frozenset({"toys_mine", "toys_price", "toys_bare", "toys_nothing", "mine", "desk_pass_on"}))
SURESH = replace(RAVI, id=8, name="Suresh", role="manager")
toys = FastMCP("toys", mask_error_details=True)
both = {"roles": ["staff", "manager"], "kind": "read"}


@toys.tool(meta=both)
async def mine(colour: str = "", me: Caller = Depends(caller)) -> str:
    return f"{me.name}'s {colour} toy"


@toys.tool(meta={"roles": ["manager"], "kind": "read"})
async def price() -> str:
    return "9"


@toys.tool(meta=both)
async def unlisted() -> str:
    return "on no agent's list"


@toys.tool
async def bare() -> str:
    return "says no roles"


@toys.tool(meta=both)
async def broken() -> str:
    raise RuntimeError("secret detail")


@pytest.fixture
def registry(tmp_path):
    folder = tmp_path / "skills" / "play-nicely"
    folder.mkdir(parents=True)
    (folder / "SKILL.md").write_text("---\nname: play-nicely\ndescription: How to share toys.\n---\nTake turns.\n")
    return server.build([Module("toys", str(tmp_path), tools=toys), Module("plain", str(tmp_path / "none"))], {"general": "questions"})


@contextmanager
def acting(me):
    token = current_caller.set(me)
    try:
        yield
    finally:
        current_caller.reset(token)


def call(registry, me, name, **inputs) -> str:
    async def go():
        return (await registry.call_tool(name, inputs)).content[0].text
    if me is None:
        return asyncio.run(go())
    with acting(me):
        return asyncio.run(go())


def names(registry, me) -> set[str]:
    with acting(me):
        return {t.name for t in asyncio.run(registry.list_tools())}


def test_a_tool_knows_who_calls(registry):
    assert call(registry, RAVI, "toys_mine", colour="red") == "Ravi's red toy"


def test_the_list_shows_only_what_this_caller_may_use(registry):
    assert names(registry, RAVI) == {"toys_mine", "desk_pass_on"}
    assert names(registry, SURESH) == {"toys_mine", "toys_price", "desk_pass_on"}
    assert names(registry, replace(RAVI, role="vendor")) == set()
    assert asyncio.run(registry.list_tools()) == []      # nobody


@pytest.mark.parametrize("me, tool", [
    (RAVI, "toys_price"),                                # wrong role
    (RAVI, "toys_unlisted"),                             # not on the agent's list
    (RAVI, "toys_bare"),                                 # the tool names no roles
    (RAVI, "toys_nothing"),                              # no such tool
    (RAVI, "mine"),                                      # only its full name works
    (replace(RAVI, role="vendor"), "toys_mine"),
    (replace(RAVI, tools=frozenset()), "desk_pass_on"),
    (None, "toys_mine"),                                 # nobody
])
def test_every_refusal_is_the_same(registry, me, tool):
    with pytest.raises(ToolError) as e:
        call(registry, me, tool)
    assert str(e.value) == "Not available."


def test_the_caller_is_not_an_input_and_cannot_be_sent(registry):
    with acting(RAVI):
        [tool] = [t for t in asyncio.run(registry.list_tools()) if t.name == "toys_mine"]
    assert set(tool.parameters["properties"]) == {"colour"}
    with pytest.raises(Exception):
        call(registry, RAVI, "toys_mine", me={"tenant": 2, "id": 1, "name": "Eve", "role": "manager", "address": "x"})


def test_pass_on_names_the_other_desk(registry):
    assert json.loads(call(registry, RAVI, "desk_pass_on", to="general")) == {"ended": True, "pass_to": "general"}
    assert json.loads(server.DONE) == {"ended": True}


def test_calls_are_noted_without_their_inputs(registry):
    seen = []
    token = policy.calls.set(seen)
    try:
        call(registry, RAVI, "toys_mine", colour="red")
        with pytest.raises(ToolError):
            call(registry, RAVI, "toys_price")           # refused: not a call
    finally:
        policy.calls.reset(token)
    [one] = seen
    assert set(one) == {"tool", "ms"} and one["tool"] == "toys_mine" and isinstance(one["ms"], int)


def test_a_failure_is_noted_and_does_not_show_its_details(registry):
    me, seen = replace(RAVI, tools=frozenset({"toys_broken"})), []
    token = policy.calls.set(seen)
    try:
        with pytest.raises(ToolError) as e:
            call(registry, me, "toys_broken")
    finally:
        policy.calls.reset(token)
    assert "secret" not in str(e.value) and [s["tool"] for s in seen] == ["toys_broken"]


def test_skills_are_readable(registry):
    result = asyncio.run(registry.read_resource("skill://play-nicely/SKILL.md"))
    assert "Take turns." in result.contents[0].content


def test_the_same_rules_hold_through_a_client(registry):
    async def go():
        async with Client(registry) as c:
            listed = {t.name for t in await c.list_tools()}
            said = (await c.call_tool("toys_mine", {"colour": "red"})).content[0].text
            with pytest.raises(ToolError, match="Not available."):
                await c.call_tool("toys_price", {})
            skill = await c.read_resource("skill://play-nicely/SKILL.md")
            return listed, said, skill[0].text
    with acting(RAVI):
        listed, said, skill = asyncio.run(go())
    assert listed == {"toys_mine", "desk_pass_on"} and said == "Ravi's red toy" and "Take turns." in skill
