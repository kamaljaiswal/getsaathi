"""Stops private names, real-looking phone numbers and settings files before they are committed.

    python scripts/leakcheck.py            every tracked file
    python scripts/leakcheck.py --staged   what is about to be committed, and who will be shown as its author
    python scripts/leakcheck.py --ci       on GitHub, where nobody's private names are known

Names to look for are in `.private-names`, one on each line. That file is never committed.
The values in your own `.env` are looked for too, and never shown.
"""
import re
import subprocess
import sys
from pathlib import Path

MADE_UP = re.compile(r"^(91)?(0{10}|1{10}|9100000\d{3})$")   # numbers nobody can own
NUMBER = re.compile(r"(?<![\d.])\d(?:[ ()-]{0,2}\d){9,}(?!\d)")
DATE = re.compile(r"\b\d{4}-\d\d-\d\d([ T]\d\d:\d\d(:\d\d)?)?")
KEY = re.compile(r"\b(sk|pk|rk|key|token)[_-](?=\w*\d)\w{16,}|\bEAA[A-Za-z0-9]{40,}")
SKIP = {"requirements.txt"}


def git(*args: str) -> str:
    return subprocess.run(["git", *args], check=True, capture_output=True).stdout.decode("utf-8", "replace")


def phones(line: str) -> list[str]:
    """Runs of digits as long as a phone number. A longer run may be two, side by side."""
    out = []
    for run in NUMBER.findall(DATE.sub(" ", line)):
        digits = re.sub(r"\D", "", run)
        out += [digits] if len(digits) <= 13 else [d for d in re.findall(r"\d+", run) if 10 <= len(d) <= 13]
    return [d for d in out if not MADE_UP.match(d)]


def own_keys(root: Path) -> list[str]:
    if not (root / ".env").exists():
        return []
    values = [line.partition("=")[2].strip().strip("\"'") for line in (root / ".env").read_text().splitlines() if not line.startswith("#")]
    return [v for v in values if len(v) >= 12]


def main() -> int:
    staged = "--staged" in sys.argv
    files = git("diff", "--cached", "--name-only", "--diff-filter=ACMR") if staged else git("ls-files")
    root = Path(git("rev-parse", "--show-toplevel").strip())
    names_file, keys = root / ".private-names", own_keys(root)
    names = [n.strip().lower() for n in names_file.read_text().splitlines() if n.strip()] if names_file.exists() else []
    if not names and "--ci" not in sys.argv:
        print("leakcheck: .private-names is missing or empty, so private names cannot be checked")
        return 1
    found = []
    for f in filter(None, files.split("\n")):
        name = Path(f).name
        found += [f"{f}: a private name in the file's name" for private in names if private in f.lower()]
        if name.startswith(".env") and name != ".env.example":
            found.append(f"{f}: a settings file")
            continue
        text = git("show", f":{f}")
        for n, line in enumerate(text.splitlines(), 1):
            found += [f"{f}:{n}: a private name" for private in names if private in line.lower()]
            found += [f"{f}:{n}: a key from your .env" for key in keys if key in line]
            found += [f"{f}:{n}: looks like a key"] if KEY.search(line) else []
            found += [f"{f}:{n}: looks like a real phone number" for _ in ([] if name in SKIP else phones(line))]
        if name == ".env.example" and re.search(r"(?m)^\w*(KEY|TOKEN|SECRET|PASSWORD)=\S", text):
            found.append(f"{f}: a key or password has a value")
    if staged and not git("config", "user.email").strip().endswith("users.noreply.github.com"):
        found.append("commit author: use the GitHub no-reply address")
    print("\n".join(found) or "leakcheck: clean")
    return int(bool(found))


if __name__ == "__main__":
    sys.exit(main())
