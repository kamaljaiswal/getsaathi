"""From "it is broken" to closed."""
from agentkit.module import Module
from saathi.modules.complaints.ask import AskVendor, names_nobody
from saathi.modules.complaints.actions import ReportFault, not_told
from saathi.modules.complaints.cancel import Cancel
from saathi.modules.complaints.days import clash, find as find_day, find_time, hour
from saathi.modules.complaints.money import amount as cost_from, price, say as rupees
from saathi.modules.complaints.ownership import ownership
from saathi.modules.complaints.quote import Agree, Price
from saathi.modules.complaints.queries import Complaint, broken, open_on, recent, spent, stamp, unfinished, waiting
from saathi.modules.complaints.remind import Remind
from saathi.modules.complaints.repair import Close, Fix
from saathi.modules.complaints.rules import same, urgent
from saathi.modules.complaints.silence import WAIT, chase
from saathi.modules.complaints.state import works
from saathi.modules.complaints.tools import progress, router
from saathi.modules.complaints.visit import Refuse, Repaired, Visit, facts, pass_on

__all__ = ["WAIT", "chase", "clash", "cost_from", "rupees", "ownership", "MODULE", "Complaint", "broken", "facts", "find_day", "find_time", "hour", "names_nobody", "not_told", "open_on", "pass_on", "price", "progress", "recent", "same", "spent", "stamp", "unfinished", "urgent", "waiting", "works"]
MODULE = Module("complaints", __path__[0], needs=("people", "vendors", "assets", "cover",), tools=router,
                actions=(ReportFault(), Fix(), Close(), Visit(), Refuse(), Repaired(), Remind(), AskVendor(), Cancel(), Price(), Agree()))
