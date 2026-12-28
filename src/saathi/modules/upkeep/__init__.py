"""Regular service: how often a thing is due, when next, and when it was done."""
from agentkit.module import Module
from saathi.modules.upkeep.queries import Plan, done, due, history, not_told, plan, plans, schedule, told, untold
from saathi.modules.upkeep.rules import SOON, after, stands
from saathi.modules.upkeep.tools import router

__all__ = ["MODULE", "SOON", "Plan", "after", "done", "due", "history", "not_told", "plan", "plans", "schedule", "stands", "told", "untold"]
MODULE = Module("upkeep", __path__[0], needs=("people", "assets"), tools=router)
