"""Which paper covers a repair: warranty first, then AMC. Code decides, never the model."""
from agentkit.module import Module
from saathi.modules.cover.queries import decide, ending
from saathi.modules.cover.rules import Contract, Decision, phrase
from saathi.modules.cover.tools import router

__all__ = ["MODULE", "Contract", "Decision", "decide", "ending", "phrase"]
MODULE = Module("cover", __path__[0], needs=("assets", "vendors",), tools=router)
