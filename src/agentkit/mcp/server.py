"""One MCP server for all modules. Agents reach the business only through it."""
import json
from pathlib import Path
from typing import Annotated, Literal

from fastmcp import FastMCP
from fastmcp.skills.provider import SkillsDirectoryProvider
from pydantic import Field

from agentkit.mcp.policy import Policy

DONE = json.dumps({"ended": True})   # a draft was started: our code speaks next, not the model


def aside(text: str) -> str:
    """What a tool tells only the model, such as "use the other tool". If a draft is started as well, our code speaks and not the model."""
    return json.dumps({"aside": text})


KINDS = ("read", "draft", "pass")      # it only looks, it starts a draft that waits for a yes, or it hands over


def pass_on(desks: dict[str, str]):
    """The tool that hands a message over. It takes the agents there are, and tells what each is for."""
    def desk_pass_on(to: Annotated[Literal[tuple(desks)], Field(description="The desk to hand this to.")]) -> str:
        return json.dumps({"ended": True, "pass_to": to})
    desk_pass_on.__doc__ = "\n".join(["Hand this message to another desk when it is not your work. Call it alone, and add no words of your own.",
                                      "The desks:", *(f"- {name}: {wants}" for name, wants in desks.items())])
    return desk_pass_on


def build(modules, desks: dict[str, str]) -> FastMCP:
    """`desks`: each agent's name and what it is for. The tool `card` of `assets` becomes `assets_card`; a skill is read at skill://<name>/SKILL.md."""
    server = FastMCP("agentkit", middleware=[Policy()], mask_error_details=True)
    server.tool(pass_on(desks), meta={"roles": ["staff", "manager"], "kind": "pass"})
    for m in modules:
        if m.tools is not None:
            server.mount(m.tools, namespace=m.name)
    folders = [f for m in modules if (f := Path(m.path) / "skills").is_dir()]
    if folders:
        server.add_provider(SkillsDirectoryProvider(folders))
    return server


async def check(server: FastMCP) -> None:
    """A tool that does not say who may use it would be hidden from all without a word: the app does not start."""
    for tool in await server.list_tools(run_middleware=False):
        meta = tool.meta or {}
        if not meta.get("roles") or meta.get("kind") not in KINDS:
            raise RuntimeError(f"tool {tool.name}: it must say its roles, and its kind, one of {', '.join(KINDS)}")
