"""What the admin has written down to guide people: approved answers to common questions, and documents to look things up in."""
from agentkit.module import Module
from saathi.modules.guidance import meaning
from saathi.modules.guidance.queries import Answered, add_answer, add_document, answers, documents, like, remove_answer, remove_document, search
from saathi.modules.guidance.text import ANSWER, QUESTION, Unreadable, pairs, passages, read
from saathi.modules.guidance.tools import router

__all__ = ["ANSWER", "MODULE", "QUESTION", "Answered", "Unreadable", "add_answer", "add_document", "answers", "documents", "like", "meaning", "pairs", "passages", "read",
           "remove_answer", "remove_document", "search"]
MODULE = Module("guidance", __path__[0], needs=(), tools=router)
