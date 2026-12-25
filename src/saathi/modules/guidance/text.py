"""The words of a file that an admin adds, cut into passages."""
import re
import subprocess
import sys
import threading

BIGGEST = 2_000_000              # bytes
LONGEST = 200_000                # characters
PAGES = 100
PASSAGE = 900                    # characters, about
SECONDS = 10                     # to get the words out of a PDF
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
