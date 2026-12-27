"""The weekly report: figures from here, words and file from an agent at Sarvam, checked here before anybody sees it."""
from agentkit.module import Module
from saathi.modules.reports.figures import figures
from saathi.modules.reports.look import Look, clear_enough, look, save, weekly
from saathi.modules.reports.queries import Report, begin, failed, get, lately, making, opened, pdf, ready, recent, retry, started, to_do, until
from saathi.modules.reports.rules import FILE, wrong

__all__ = ["FILE", "MODULE", "Look", "Report", "begin", "clear_enough", "failed", "figures", "get", "lately", "look", "making", "opened", "pdf", "ready", "recent", "retry", "save",
           "started", "to_do", "until", "weekly", "wrong"]
MODULE = Module("reports", __path__[0], needs=("people", "vendors", "assets", "cover", "complaints", "checks", "stats"))
