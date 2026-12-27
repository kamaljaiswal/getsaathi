"""Which of the agents' words go out. A claim that our code did not make true is never passed on."""
from dataclasses import replace

from agentkit import drafts
from agentkit.graph import Turn
from agentkit.messages import Outbound
from saathi.app import tongues, truth, words
from saathi.app.phrases import NOT_CLOSED, NOT_DONE, NOT_SAFE, NOT_SURE
from saathi.app.peril import WARNINGS
from saathi.modules import complaints


def from_agents(turn: Turn, draft) -> None:
    """Every agent that was asked may have a part to say. With a draft, its own question tells the truth and is enough."""
    for answer in turn.answers:
        looked_up, counted = any(t.startswith(truth.LOOKS) for t in answer.tools), any(t.startswith("stats_") for t in answer.tools)
        text = answer.text
        if not text or words.calls_it_safe(text) and WARNINGS & set(turn.told):       # they are warned already: once is enough
            continue
        if words.calls_it_safe(text):
            own, turn.blocked = Outbound(turn.me.address, NOT_SAFE), truth.SAFE
        elif draft and words.CONFIRMS.search(text):
            own, turn.blocked = None, "asks to confirm"
        elif words.claims_done(text, looked_up, counted):
            own, turn.blocked = None if draft else Outbound(turn.me.address, NOT_DONE), truth.DONE
        elif answer.fault == truth.NUMBERS:
            own, turn.blocked = None if draft else Outbound(turn.me.address, NOT_SURE), truth.NUMBERS
        elif not draft and not looked_up and turn.facts and not text.endswith("?") and complaints.works(turn.me.said):
            own = Outbound(turn.me.address, NOT_CLOSED)          # "it works" and nothing was started: never just agree
        else:
            own = None if draft and text.endswith("?") else Outbound(turn.me.address, text, english=turn.me.language not in tongues.AGENTS_WRITE)
        if own and all(o.text != own.text for o in turn.out):
            turn.out.append(own)


def ask_again(turn: Turn, asked: Outbound) -> None:
    """The open question after an answer. A written answer and a plain question go as one message, saying why we ask."""
    if turn.written and not asked.buttons and [o.text for o in turn.out] == [turn.written]:
        turn.out[0] = replace(asked, text=f"{turn.written}\n\nI am still waiting on your earlier request: {asked.text} Or say no to leave it.")
    else:
        turn.out.append(asked)


def already_asked(turn: Turn, draft) -> bool:
    """A reminder we sent unasked is not repeated under every answer. A later plain yes asks it again before anything is done."""
    before = turn.draft
    return bool(turn.out and turn.label != "greeting" and before and (before.id, before.version) == (draft.id, draft.version)
                and hasattr(drafts.ACTIONS[draft.action], "declined"))
