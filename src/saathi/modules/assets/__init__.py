"""What we look after, and which one a person means."""
from agentkit.module import Module
from saathi.modules.assets.buying import all_bought, bill, buy, pictures, plate
from saathi.modules.assets.instead import named_instead, where
from saathi.modules.assets.leaving import HOW, Left, back, gone, leave, left
from saathi.modules.assets.numbers import digits
from saathi.modules.assets.profile import Profile, describe, move, profiles
from saathi.modules.assets.queries import Asset, everything, from_source, get
from saathi.modules.assets.register import named, UNKNOWN, Register, add, planned, tidy
from saathi.modules.assets.rules import by_tag, find, names_another, pick
from saathi.modules.assets.saying import in_full, which
from saathi.modules.assets.tools import router

__all__ = ["by_tag", "from_source", "in_full", "digits", "HOW", "Left", "back", "gone", "leave", "left", "Profile", "describe", "move", "profiles", "all_bought", "bill", "buy", "pictures", "plate", "UNKNOWN", "named", "add", "planned", "tidy", "MODULE", "Asset", "everything", "get", "find", "named_instead", "names_another", "pick", "where", "which"]
MODULE = Module("assets", __path__[0], needs=("people",), tools=router, actions=(Register(),))
