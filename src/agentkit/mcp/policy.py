"""Who may use which tool. Deny by default: a missing tool and a forbidden one get the same answer."""
import time
from contextvars import ContextVar

from fastmcp.exceptions import ToolError
from fastmcp.server.middleware import Middleware

from agentkit.identity import Caller, current_caller

# When set to a list, gets {"tool": name, "ms": int} for each call that was let through. Never the inputs.
calls: ContextVar[list | None] = ContextVar("calls", default=None)


def allowed(me: Caller | None, tool) -> bool:
    """Known caller, tool on the running agent's list, and role on the tool's list."""
    if me is None or tool is None or tool.name not in me.tools:
        return False
    return me.role in (tool.meta or {}).get("roles", ())


class Policy(Middleware):
    async def on_list_tools(self, context, call_next):
        me = current_caller.get(None)
        return [t for t in await call_next(context) if allowed(me, t)]

    async def on_call_tool(self, context, call_next):
        name = context.message.name
        tool = await context.fastmcp_context.fastmcp.get_tool(name)
        if not allowed(current_caller.get(None), tool):
            raise ToolError("Not available.")
        start = time.perf_counter()
        try:
            return await call_next(context)
        finally:
            if (seen := calls.get()) is not None:
                seen.append({"tool": name, "ms": round((time.perf_counter() - start) * 1000)})
