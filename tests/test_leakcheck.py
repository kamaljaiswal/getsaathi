"""The last guard before anything is public. The numbers are put together here, so that this file holds none."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
import leakcheck  # noqa: E402

A, B = "98450" + "12345", "98450" + "12346"


def test_phone_numbers_are_seen_however_they_are_written():
    for line in (f"Call me on {A}.", f"{A} {B}", f"({A[:5]}) {A[5:]}", f"n{A}", f"tel_{A}", f"+91 {A[:5]} {A[5:]}", f"91-{A}", f"{A[:5]}.{A[5:]}", f"{A[:5]}/{A[5:]}",
                 f"{A[:5]}\t{A[5:]}", f"{A[:5]}\u00a0{A[5:]}", f"{A[:5]} {A[5:]} {B[:5]} {B[5:]}"):
        assert leakcheck.phones(line), line


def test_other_numbers_are_not():
    for line in ("2026-12-26 20:00+00", "911111111111", "919100000001", "from 2026-12-25 to 2026-12-30", "port 55440:5432", "0.1234567890123"):
        assert not leakcheck.phones(line), line


def test_keys():
    for key in ("sk_" + "a1b2c3d4" * 3, "sk-" + "a1b2c3d4" * 3, "EAA" + "aB3" * 20):
        assert leakcheck.KEY.search(f"k: {key}") and leakcheck.KEY.search(f"use {key} now")
    for line in ("key_of_the_first_module", "sk_or_something_long_here", "token-based"):
        assert not leakcheck.KEY.search(line)


def test_an_address_is_let_through_for_three_old_commits_only():
    known = leakcheck.AUTHOR_IS_FINE
    assert {k[:7] for k in known} == {"62fb712", "e2e0f07", "6f63d9d"} and all(len(k) == 40 for k in known)
    assert not leakcheck.authors([*(f"{k} me@example.com" for k in known), f"{'a' * 40} 1+me@users.noreply.github.com"])
    assert leakcheck.authors([f"{'a' * 40} me@example.com"]) == ["an earlier commit: author me@example.com"]
