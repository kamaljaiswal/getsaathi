"""Stops private names, real-looking phone numbers and settings files before they are committed.

    python scripts/leakcheck.py            every tracked file
    python scripts/leakcheck.py --staged   what is about to be committed, and who will be shown as its author

Names to look for are in `.private-names`, one on each line. That file is never committed.
"""
import re
import subprocess
import sys
from pathlib import Path

MADE_UP = re.compile(r"^(91)?(0{10}|1{10}|9100000\d{3})$")   # numbers nobody can own
NUMBER = re.compile(r"(?<![\w.])\+?\d[\d -]{8,}\d(?![\w.])")
SKIP = {"requirements.txt"}


def git(*args: str) -> str:
    return subprocess.run(["git", *args], check=True, capture_output=True).stdout.decode("utf-8", "replace")


def main() -> int:
    staged = "--staged" in sys.argv
    files = git("diff", "--cached", "--name-only", "--diff-filter=ACMR") if staged else git("ls-files")
    names_file = Path(git("rev-parse", "--show-toplevel").strip()) / ".private-names"
    names = [n.strip().lower() for n in names_file.read_text().splitlines() if n.strip()] if names_file.exists() else []
    if staged and not names:
        print("leakcheck: .private-names is missing or empty, so private names cannot be checked")
        return 1
    found = []
    for f in filter(None, files.split("\n")):
        name = Path(f).name
        if name.startswith(".env") and name != ".env.example":
            found.append(f"{f}: a settings file")
            continue
        text = git("show", f":{f}")
        for n, line in enumerate(text.splitlines(), 1):
            found += [f"{f}:{n}: a private name" for private in names if private in line.lower()]
            for number in [] if name in SKIP else NUMBER.findall(line):
                digits = re.sub(r"\D", "", number)
                if 10 <= len(digits) <= 13 and not MADE_UP.match(digits):
                    found.append(f"{f}:{n}: looks like a real phone number")
        if name == ".env.example" and re.search(r"(?m)^\w*(KEY|TOKEN|SECRET|PASSWORD)=\S", text):
            found.append(f"{f}: a key or password has a value")
    if staged and not git("config", "user.email").strip().endswith("users.noreply.github.com"):
        found.append("commit author: use the GitHub no-reply address")
    print("\n".join(found) or "leakcheck: clean")
    return int(bool(found))


if __name__ == "__main__":
    sys.exit(main())
