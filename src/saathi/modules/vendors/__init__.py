"""Who repairs things, and whether they agreed to hear from us."""
from agentkit.module import Module
from saathi.modules.vendors.connect import Connect
from saathi.modules.vendors.queries import Vendor, add, at, change, everyone, get, named, remember_language

__all__ = ["MODULE", "Vendor", "add", "at", "change", "everyone", "get", "named", "remember_language"]
MODULE = Module("vendors", __path__[0], needs=(), actions=(Connect(),))
