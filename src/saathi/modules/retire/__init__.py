"""Taking a thing off the list when it has left the place."""
from agentkit.module import Module
from saathi.modules.retire.action import Retire
from saathi.modules.retire.tools import router

__all__ = ["MODULE"]
MODULE = Module("retire", __path__[0], needs=("people", "vendors", "assets", "cover", "complaints"), tools=router, actions=(Retire(),))
