"""The words of a file that an admin adds: a document cut into passages, or a table of answers."""
import csv
import io
import re
import subprocess
import sys
import threading

BIGGEST = 2_000_000              # bytes
LONGEST = 200_000                # characters
PAGES = 100
PASSAGE = 900                    # characters, about
SECONDS = 10                     # to get the words out of a PDF
QUESTION, ANSWER = (3, 200), (2, 600)     # shortest and longest of each
MEMORY = 512 * 1024 * 1024

# A small PDF can be made to take for ever, so it is read by a program of its own that we can stop.
_APART = f"""
import io, sys
try:
    import resource
    resource.setrlimit(resource.RLIMIT_AS, ({MEMORY}, {MEMORY}))
except (ImportError, ValueError, OSError):
    pass
from pypdf import PdfReader
pages = PdfReader(io.BytesIO(sys.stdin.buffer.read())).pages
if len(pages) > {PAGES}:
    sys.exit(3)
sys.stdout.buffer.write("\\n\\n".join(page.extract_text() or "" for page in pages).encode("utf-8", "replace"))
"""
_one_at_a_time = threading.Lock()


def _pdf(raw: bytes) -> str:
    try:
        with _one_at_a_time:      # no environment: it has no use for our keys
            done = subprocess.run([sys.executable, "-I", "-c", _APART], input=raw, capture_output=True, timeout=SECONDS, env={})
    except subprocess.TimeoutExpired:
        raise Unreadable("This PDF takes too long to read. Please save it again, or add it as text.") from None
    if done.returncode == 3:
        raise Unreadable(f"This file is too long. The limit is {PAGES} pages.")
    if done.returncode:
        raise Unreadable("I could not open this PDF.")
    return done.stdout.decode("utf-8", "replace")


class Unreadable(Exception):
    """Said to the admin as it is."""


def pairs(name: str, raw: bytes) -> list[tuple[str, str]]:
    """Questions and answers from a CSV file with those two columns. One wrong row refuses the file, so none is half added."""
    if not name.lower().endswith(".csv"):
        raise Unreadable("Please add a CSV file.")
    try:
        table = csv.DictReader(io.StringIO(raw.decode("utf-8-sig").replace("\x00", ""), newline=""), strict=True)
        names = {(n or "").strip().lower(): n for n in table.fieldnames or []}
        if "question" not in names or "answer" not in names:
            raise Unreadable('The first row must name two columns: "question" and "answer".')
        found = {}
        for row in table:
            question, answer = (" ".join((row[names[k]] or "").split()) for k in ("question", "answer"))
            if not question and not answer:
                continue
            for what, value, (least, most) in (("question", question, QUESTION), ("answer", answer, ANSWER)):
                if not least <= len(value) <= most:
                    raise Unreadable(f"Line {table.line_num}: the {what} must be {least} to {most} characters. Nothing was added.")
            found.setdefault(question.lower(), (question, answer))
    except UnicodeDecodeError:
        raise Unreadable('This file is not plain text. Please save it as "CSV UTF-8".') from None
    except csv.Error:
        raise Unreadable("I could not read this CSV file. Please check its quotes.") from None
    if not found:
        raise Unreadable("I found no questions in this file.")
    return list(found.values())


def read(name: str, raw: bytes) -> str:
    """The text of a PDF, or of a plain or Markdown file. A scanned page is a picture: it has no text to read."""
    if len(raw) > BIGGEST:
        raise Unreadable("This file is too big. The limit is 2 MB.")
    if name.lower().endswith(".pdf"):
        text = _pdf(raw)
    elif name.lower().endswith((".txt", ".md")):
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise Unreadable("This file is not plain text. Please save it as UTF-8.") from None
    else:
        raise Unreadable("Please add a PDF, a text file or a Markdown file.")
    text = text.replace("\x00", "").strip()
    if not text:
        raise Unreadable("I found no text in this file. A scanned page cannot be read yet.")
    if len(text) > LONGEST:
        raise Unreadable("This file has too much text. Please split it.")
    return text


def passages(text: str) -> list[str]:
    """Whole paragraphs together while they fit. A very long one is cut at a space."""
    out, now = [], ""
    for block in re.split(r"\n\s*\n", text):
        block = " ".join(block.split())
        while len(block) > PASSAGE:
            cut = block.rfind(" ", 0, PASSAGE)
            cut = cut if cut > 0 else PASSAGE
            out, block, now = out + ([now] if now else []) + [block[:cut]], block[cut:].strip(), ""
        if now and len(now) + len(block) >= PASSAGE:
            out, now = out + [now], ""
        now = f"{now} {block}".strip()
    return out + ([now] if now else [])
