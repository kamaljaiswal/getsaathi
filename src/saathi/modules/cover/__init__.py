"""Which paper covers a repair: warranty first, then AMC. Code decides, never the model."""
from agentkit.module import Module
from saathi.modules.cover.costs import paid, pay
from saathi.modules.cover.queries import decide, ending, papers
from saathi.modules.cover.paper import FIELDS, meaning
from saathi.modules.cover.record import Record
from saathi.modules.cover.renew import Renew, about, due, is_renewed, missed, not_told, was_asked
from saathi.modules.cover.rules import KINDS, Contract, Decision, choose, lapsed, phrase
from saathi.modules.cover.tools import router

__all__ = ["paid", "pay", "FIELDS", "KINDS", "MODULE", "Contract", "Decision", "about", "choose", "decide", "due", "ending", "is_renewed", "lapsed", "meaning", "missed", "not_told", "papers", "phrase", "was_asked"]
MODULE = Module("cover", __path__[0], needs=("people", "assets", "vendors",), tools=router, actions=(Record(), Renew()))
