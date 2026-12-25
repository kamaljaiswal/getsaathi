"""Who is writing, and whom to tell."""
from agentkit.module import Module
from saathi.modules.people.queries import at, everyone, get, managers, member, remember_language

__all__ = ["MODULE", "at", "everyone", "get", "managers", "member", "remember_language"]
MODULE = Module("people", __path__[0], needs=())
