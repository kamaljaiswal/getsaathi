"""One MCP server for all modules. Agents reach the business only through it."""
import json
from pathlib import Path
from typing import Annotated

from fastmcp import FastMCP
from fastmcp.skills.provider import SkillsDirectoryProvider
from pydantic import Field

from agentkit.mcp.policy import Policy

DONE = json.dumps({"ended": True})   # a draft was started: our code speaks next, not the model


def desk_pass_on(to: Annotated[str, Field(description="The name of the desk, exactly as in your instructions.")]) -> str:
    """Hand this message to another desk when it is not your work. Call it alone, and add no words of your own."""
    return json.dumps({"ended": True, "pass_to": to})


def build(modules) -> FastMCP:
    """The tool `card` of `assets` becomes `assets_card`; a skill is read at skill://<name>/SKILL.md."""
    server = FastMCP("agentkit", middleware=[Policy()], mask_error_details=True)
    server.tool(desk_pass_on, meta={"roles": ["staff", "manager"], "kind": "pass"})
    for m in modules:
        if m.tools is not None:
            server.mount(m.tools, namespace=m.name)
    folders = [f for m in modules if (f := Path(m.path) / "skills").is_dir()]
    if folders:
        server.add_provider(SkillsDirectoryProvider(folders))
    return server
