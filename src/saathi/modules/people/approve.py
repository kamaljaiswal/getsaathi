"""What staff want to add is put to the managers. The first yes counts."""
from agentkit import drafts
from agentkit.identity import Caller
from agentkit.messages import Outbound
from saathi.modules.people.queries import get, managers


def listed(names: list[str]) -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


async def who(c) -> str:
    return listed([m.name for m in await managers(c)] or ["a manager"])


async def ask_managers(c, me: Caller, action: str, data: dict, what: str) -> list[Outbound]:
    """Each manager gets the same question. `by` and `source` tell who asked, and which ones are the same."""
    there = await managers(c)
    if not there:
        return [Outbound(me.address, "There is no manager I can ask, so I have not saved it.")]
    out = [Outbound(me.address, f"Good. I have asked {await who(c)} to approve {what}.")]
    for m in there:
        out += await drafts.ask(c, me, m, action, {**data, "by": me.id, "source": me.turn})
    return out


async def say_lapsed(c, data: dict, what: str) -> list[Outbound]:
    """No manager answered in time: whoever asked should not go on waiting."""
    asked = await get(c, data["by"]) if data.get("by") else None
    return [Outbound(asked.address, f"Nobody has approved {what}, so it is not saved. If it is still needed, please talk to {await who(c)}, then tell me again.")
            ] if asked and asked.address else []


async def say_refused(c, me: Caller, data: dict, what: str) -> list[Outbound]:
    """A manager said no: whoever asked should not wait for it."""
    asked = await get(c, data["by"]) if data.get("by") else None
    return [Outbound(asked.address, f"{me.name} did not approve {what}, so it is not saved. Please talk to them.")] if asked and asked.address else []
