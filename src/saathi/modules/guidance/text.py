"""The words of a file that an admin adds, cut into passages."""
import io
import re

BIGGEST = 2_000_000              # bytes
LONGEST = 200_000                # characters
PAGES = 100
PASSAGE = 900                    # characters, about


class Unreadable(Exception):
    """Said to the admin as it is."""


def read(name: str, raw: bytes) -> str:
    """The text of a PDF, or of a plain or Markdown file. A scanned page is a picture: it has no text to read."""
    if len(raw) > BIGGEST:
        raise Unreadable("This file is too big. The limit is 2 MB.")
    if name.lower().endswith(".pdf"):
        from pypdf import PdfReader
        try:
            pages = PdfReader(io.BytesIO(raw)).pages
            if len(pages) > PAGES:
                raise Unreadable(f"This file is too long. The limit is {PAGES} pages.")
            text = "\n\n".join(page.extract_text() or "" for page in pages)
        except Unreadable:
            raise
        except Exception:
            raise Unreadable("I could not open this PDF.") from None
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
