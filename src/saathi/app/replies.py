"""Which of the agents' words go out. A claim that our code did not make true is never passed on."""
from agentkit.graph import Turn
from agentkit.messages import Outbound
from saathi.app import words
from saathi.app.phrases import NOT_DONE, NOT_SAFE, WARNING


def from_agents(turn: Turn, draft, looked_up: bool) -> None:
    """Every agent that was asked may have a part to say. With a draft, its own question tells the truth and is enough."""
    for answer in turn.answers:
        text = answer.text
        if not text or words.calls_it_safe(text) and WARNING in turn.told:       # they are warned already: once is enough
            continue
        if words.calls_it_safe(text):
            own = Outbound(turn.me.address, NOT_SAFE)
        elif words.claims_done(text, looked_up):
            own = None if draft else Outbound(turn.me.address, NOT_DONE)
        else:
            own = None if draft and text.endswith("?") else Outbound(turn.me.address, text, english=False)
        if own and all(o.text != own.text for o in turn.out):
            turn.out.append(own)
