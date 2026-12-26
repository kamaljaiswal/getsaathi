"""Who is writing, and whom to tell."""
from agentkit.module import Module
from saathi.modules.people import rules
from saathi.modules.people.approve import ask_managers, say_lapsed, say_refused, who
from saathi.modules.people.queries import at, change, changed_at, everyone, get, managers, member, remember_language

__all__ = ["MODULE", "ask_managers", "at", "change", "changed_at", "everyone", "get", "managers", "member", "remember_language", "rules", "say_lapsed", "say_refused", "who"]
MODULE = Module("people", __path__[0], needs=())
