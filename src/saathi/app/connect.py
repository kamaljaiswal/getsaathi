"""Set up a place for real people on WhatsApp. Numbers are typed here by whoever runs it, and kept in no file.

    python -m saathi.app.connect sample/<file>.yaml <key>=<number> <key>=<number>

A key is the name of a person or vendor in that file. Numbers are in full, with the country code and digits only. Whoever has no number here gets no messages.
Only name people who agreed to it.
"""
import sys
from pathlib import Path

import yaml

from agentkit.channels.whatsapp import NAME
from saathi.app import sample, wiring
from saathi.app.settings import settings


def numbers(place: dict, given: list[str]) -> dict[str, str]:
    known = {p["key"]: p.get("role") for p in [*place["people"], *place["vendors"]]}
    out = {}
    for word in given:
        key, _, number = word.partition("=")
        if key not in known:
            raise ValueError(f"{key} is not in this file. It has: {', '.join(known)}")
        if not (number.isascii() and number.isdigit() and 8 <= len(number) <= 15) or number.startswith("0"):
            raise ValueError(f"the number of {key} must have the country code and only digits")
        out[key] = f"{NAME}:{number}"
    if len(set(out.values())) < len(out):
        raise ValueError("two people have the same number")
    if not any(known[key] == "manager" for key in out):
        raise ValueError("a manager must have a number")
    return out


def main() -> None:
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    file = Path(sys.argv[1])
    try:
        real = numbers(yaml.safe_load(file.read_text()), sys.argv[2:])
    except ValueError as e:
        sys.exit(f"Not done: {e}.")
    wiring.prepare()
    sample.load(settings().owner_url, file, real=real)
    print(f"Done. {', '.join(real)} can now write to Saathi on WhatsApp.")


if __name__ == "__main__":
    main()
