"""Counts and sums over everything on record. Code counts, never the model. Chat and panel read the same figures."""
from agentkit.module import Module
from saathi.modules.stats.figures import Event, everything, life, most_repaired, repairs as everything_repaired
from saathi.modules.stats.periods import period
from saathi.modules.stats.tools import router

__all__ = ["MODULE", "Event", "everything", "everything_repaired", "life", "most_repaired", "period"]
MODULE = Module("stats", __path__[0], needs=("people", "vendors", "assets", "cover", "complaints", "checks", "upkeep"), tools=router)
