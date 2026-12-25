"""Which paper covers a repair: warranty first, then AMC. Code decides, never the model."""
from agentkit.module import Module
from saathi.modules.cover.queries import decide, ending, papers
from saathi.modules.cover.record import Record
from saathi.modules.cover.rules import KINDS, Contract, Decision, choose, phrase
from saathi.modules.cover.tools import router

__all__ = ["KINDS", "MODULE", "Contract", "Decision", "choose", "decide", "ending", "papers", "phrase"]
MODULE = Module("cover", __path__[0], needs=("people", "assets", "vendors",), tools=router, actions=(Record(),))
