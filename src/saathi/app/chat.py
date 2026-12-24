"""Try Saathi in the terminal, with a made-up place and nobody's real phone.

    python -m saathi.app.chat [name of a file in sample/]

Needs a Postgres database and SARVAM_API_KEY. The place is made new each time; nothing else is touched.
"""
import asyncio
import sys
import uuid
from pathlib import Path

import yaml

from agentkit.channels.console import Console, parse
from agentkit.messages import Inbound
from agentkit.storage import inbox
from saathi.app import sample, wiring
from saathi.app.settings import settings

PLACES = Path(__file__).parents[3] / "sample"


async def talk(place: dict, prefix: str) -> None:
    people = [p["key"] for p in [*place["people"], *place["vendors"]]]
    now = next(p["key"] for p in place["people"] if p["role"] == "staff")
    print(f"{place['place']}: a made-up place. Speak as anybody, for example \"{now}> ...\".")
    print("People: " + ", ".join(f"{p['key']} ({p.get('role', 'vendor')})" for p in [*place["people"], *place["vendors"]]) + ". Empty line: stop.")
    async with wiring.running({prefix: Console()}) as app:
        while line := (await asyncio.to_thread(input, f"\n{now}> ")).strip():
            now, text = parse(line, people, now)
            if text:
                await app.receive(Inbound(uuid.uuid4().hex, f"{prefix}:{now}", "text", text))
                while not await inbox.idle():
                    await asyncio.sleep(0.2)
                await asyncio.sleep(0.6)   # let the last answer be printed before asking for the next line


def main() -> None:
    places = sorted(PLACES.glob("*.yaml"), key=lambda p: "main: true" not in p.read_text())   # the main one first
    file = next((p for p in places if p.stem == sys.argv[1]), None) if len(sys.argv) > 1 else places[0]
    if not file:
        sys.exit("Choose one of: " + ", ".join(p.stem for p in places))
    if not settings().has_sarvam_key:
        sys.exit("Put SARVAM_API_KEY in .env first.")
    wiring.prepare()
    prefix = f"console-{uuid.uuid4().hex[:8]}"
    sample.load(settings().owner_url, file, prefix)
    asyncio.run(talk(yaml.safe_load(file.read_text()), prefix))


if __name__ == "__main__":
    main()
