"""Who is asking. Set by our code from the verified address, never from anything a model or a message says."""
from contextvars import ContextVar
from dataclasses import dataclass


@dataclass(frozen=True)
class Manner:
    """How we speak in their place. Words only: it gives nobody a right."""
    thing: str = "machine"       # what one of their things is called
    tone: str = ""
    examples: tuple[str, ...] = ()       # what somebody there may write


@dataclass(frozen=True)
class Caller:
    tenant: int
    id: int                      # in the person table, or the vendor table
    name: str
    role: str                    # staff | manager | vendor. A vendor never reaches an agent or a tool
    address: str
    language: str = "en"
    own_letters: bool = True     # False: they write it in English letters
    tools: frozenset[str] = frozenset()   # what the running agent may use; the MCP server checks it
    turn: str = ""               # the message being answered
    said: str = ""               # their own words, to notice what a model made up
    manner: Manner = Manner()

    @property
    def who(self) -> str:
        """Person 1 and vendor 1 are not the same."""
        return f"{'vendor' if self.role == 'vendor' else 'person'}:{self.id}"


current_caller: ContextVar[Caller] = ContextVar("current_caller")   # no default: without a caller, everything fails


def caller() -> Caller:
    """In a tool: `me: Caller = Depends(caller)`. It never shows in the tool's inputs."""
    return current_caller.get()
