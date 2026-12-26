"""What a business module tells the app about itself, and what a change must look like."""
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable, Protocol

from agentkit.identity import Caller
from agentkit.messages import Outbound


@dataclass(frozen=True)
class Ask:
    """Something is missing. One question, in words, never numbered."""
    field: str                   # handed back to `read` with the answer
    question: str                # in English; translated on the way out
    no_is_answer: bool = False   # True for "Did they come?". Otherwise "no" drops the draft
    quick: tuple[str, ...] = ()  # answers often given, for a page to offer as buttons. Words like any others


@dataclass(frozen=True)
class Ready:
    summary: str                 # what will happen, from the database, ending in a question
    data: dict                   # everything `apply` needs; must survive JSON
    agreed: bool = False         # the answer just given was the yes: "Did they charge? I will close it after your answer."


@dataclass(frozen=True)
class Gone:
    """There is nothing left to agree to, such as when somebody else was faster."""
    text: str


class Action(Protocol):
    """A change. Nothing is saved until a person says yes to a Ready."""
    name: str                    # "<module>.<verb>"
    roles: tuple[str, ...]       # who may say yes

    async def prepare(self, c, me: Caller, data: dict) -> Ask | Ready | Gone:
        """Called again after each answer, and once more after the yes: things may have changed meanwhile."""

    async def read(self, c, me: Caller, data: dict, field: str, text: str) -> dict | None:
        """The data with the answer filled in, or None if these words do not answer the question."""

    async def apply(self, c, me: Caller, data: dict) -> list[Outbound]:
        """Save, and say whom to tell, the person who agreed included. The same transaction holds both."""


@dataclass(frozen=True)
class MorningLine:
    text: str
    rank: int                    # lowest first
    action: str | None = None    # the draft its question opens
    data: dict = field(default_factory=dict)


@dataclass(frozen=True)
class Module:
    name: str
    path: str                    # the module's folder: `__path__[0]`. Holds schema/ and skills/
    needs: tuple[str, ...] = ()
    tools: Any = None            # a FastMCP server; the tool `card` of `assets` becomes `assets_card`
    actions: tuple[Action, ...] = ()
    morning: Callable[..., Awaitable[list[MorningLine]]] | None = None


def in_order(modules: tuple[Module, ...]) -> list[Module]:
    """Needed modules first. Refuses a missing one, a circle, and two of the same name."""
    by_name = {m.name: m for m in modules}
    if len(by_name) != len(modules):
        raise RuntimeError("two modules have the same name")
    done: list[Module] = []

    def add(m: Module, above: tuple[str, ...]) -> None:
        if m in done:
            return
        if m.name in above:
            raise RuntimeError(f"modules need each other in a circle: {' > '.join([*above, m.name])}")
        for need in m.needs:
            if need not in by_name:
                raise RuntimeError(f"{m.name} needs {need}, which is not there")
            add(by_name[need], (*above, m.name))
        done.append(m)

    for m in modules:
        add(m, ())
    return done
