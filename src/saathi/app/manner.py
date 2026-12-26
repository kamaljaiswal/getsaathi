"""How we speak in one kind of place: what a thing is called there, in which tone, and what people there write.

It is written under `manner` in the place's file and changes words only: never a rule, a tool or who may do what."""
import json
import re
from dataclasses import replace

from agentkit.identity import Caller, Manner
from agentkit.storage import db

THING = re.compile(r"[a-z]+( [a-z]+)?")
LONG, MOST = 100, 5


def read(given: dict | None) -> str | None:
    """As it is kept. A mistake in the file stops the place from loading, and says what is wrong."""
    if not given:
        return None
    if not isinstance(given, dict) or set(given) - {"thing", "tone", "examples"}:
        raise ValueError("manner may have only: thing, tone, examples")
    thing, tone, examples = given.get("thing", Manner.thing), given.get("tone", ""), given.get("examples", [])
    if not isinstance(thing, str) or not THING.fullmatch(thing) or len(thing) > 20:
        raise ValueError("manner: thing must be one or two words in small letters, such as: device")
    if not isinstance(examples, list) or len(examples) > MOST:
        raise ValueError(f"manner: examples must be a list of up to {MOST}")
    if any(not isinstance(x, str) or len(x) > LONG or "\n" in x or '"' in x for x in (tone, *examples)):
        raise ValueError(f"manner: a tone or an example must be one line of up to {LONG} letters, without quotes")
    return json.dumps({"thing": thing, "tone": tone, "examples": examples})


async def known(c, me: Caller) -> Caller:
    kept = (await db.one(c, "select manner from tenant where id = %s", me.tenant))["manner"]
    return replace(me, manner=Manner(kept["thing"], kept["tone"], tuple(kept["examples"]))) if kept else me


def tell(m: Manner) -> list[str]:
    """For the agent, beside its rules."""
    out = []
    if m.thing != Manner.thing:
        out.append(f"In this place a thing is called \"{m.thing}\": write that word, never \"{Manner.thing}\".")
    if m.tone:
        out.append(f"Tone here: {m.tone}. It changes your wording only, never a rule or a fact.")
    if m.examples:
        out.append(f"If you give an example of what to write, take one of these: {' | '.join(m.examples)}.")
    return out


def example(m: Manner) -> str:
    return f" For example: {m.examples[0]}." if m.examples else ""
