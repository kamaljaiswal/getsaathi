"""Stops private names, real-looking phone numbers and settings files before they are committed.

    python scripts/leakcheck.py            every tracked file, and every earlier commit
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
NUMBER = re.compile(r"(?<![\d.])\d(?:[\s./()-]{0,3}\d){9,}(?!\d)")
DATE = re.compile(r"\b\d{4}-\d\d-\d\d([ T]\d\d:\d\d(:\d\d)?)?|\b0\.\d+")
KEY = re.compile(r"\b(sk|pk|rk|key|token)[_-](?=\w*\d)\w{16,}|\bEAA[A-Za-z0-9]{40,}")
SKIP = {"requirements.txt"}
# Their author chose to leave their address public. Only the author: all else in them is checked.
AUTHOR_IS_FINE = {"62fb71260b3019db0ad59adff4b0e0d9df537ab1",
                  "e2e0f078ee6e64b536fbae05ab9ec8a219c22119",
                  "6f63d9d83aae6ea2cd40e78a35d64a5959bbae1d"}


def git(*args: str) -> str:
    """Without the zero bytes of UTF-16, so that its plain letters can be read too."""
    return subprocess.run(["git", *args], check=True, capture_output=True).stdout.replace(b"\0", b"").decode("utf-8", "replace")


def phones(line: str) -> list[str]:
    """Runs of digits as long as a phone number, however they are broken up. A longer run may be two, side by side."""
    out = []
    for run in NUMBER.findall(DATE.sub(" ", line)):
        whole, parts = re.sub(r"\D", "", run), re.findall(r"\d+", run)
        if not MADE_UP.match(whole) and not all(MADE_UP.match(p) for p in parts):
            out.append(whole)
    return out


def own_keys(root: Path) -> list[str]:
    if not (root / ".env").exists():
        return []
    values = [line.partition("=")[2].strip().strip("\"'") for line in (root / ".env").read_text().splitlines() if not line.startswith("#")]
    return [v for v in values if len(v) >= 12]


def authors(commits: list[str]) -> list[str]:
    """Commits that show somebody's own address. Each is "<commit> <address>"."""
    return [f"an earlier commit: author {mail}" for commit, _, mail in (c.partition(" ") for c in commits)
            if commit not in AUTHOR_IS_FINE and not mail.endswith("users.noreply.github.com")]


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
    if not staged:                                       # what was once committed is public too, even if removed later
        for line in git("log", "HEAD", "-p", "--format=%an %ae %cn%n%B").splitlines():
            found += ["an earlier commit: a private name"] if any(private in line.lower() for private in names) else []
            found += ["an earlier commit: a key"] if KEY.search(line) or any(key in line for key in keys) else []
        found += authors(git("log", "HEAD", "--format=%H %ae").splitlines())
    if staged and not git("config", "user.email").strip().endswith("users.noreply.github.com"):
        found.append("commit author: use the GitHub no-reply address")
    print("\n".join(dict.fromkeys(found)) or "leakcheck: clean")
    return int(bool(found))


if __name__ == "__main__":
    sys.exit(main())
