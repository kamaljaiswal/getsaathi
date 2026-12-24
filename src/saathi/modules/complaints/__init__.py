"""From "it is broken" to closed."""
from agentkit.module import Module
from saathi.modules.complaints.actions import ReportFault
from saathi.modules.complaints.queries import Complaint, open_on, recent
from saathi.modules.complaints.actions import not_told
from saathi.modules.complaints.tools import router

__all__ = ["MODULE", "Complaint", "not_told", "open_on", "recent"]
MODULE = Module("complaints", __path__[0], needs=("people", "vendors", "assets", "cover",), tools=router, actions=(ReportFault(),))
