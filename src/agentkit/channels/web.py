"""The chat on a web page. The row in `outbound` is the message: the page collects it."""
import re

from agentkit.messages import Outbound, Receipt
from agentkit.storage import db

WORD = re.compile(r"\w+")         # bold and line breaks alone are no translation
STEPS = {"guard", "load", "settle", "route", "reply"}


class Web:
    async def send(self, message: Outbound, ref: str) -> Receipt:
        return Receipt("accepted", f"web-{ref}")


async def mark(c, addresses: list[str]) -> str:
    """Changes whenever there is something new to show."""
    got = await db.one(c, "select (select count(*) from inbound where sender = any(%s)) as said,"
                          " (select count(*) from inbound where sender = any(%s) and processed_at is null) as waiting,"
                          " (select count(*) from outbound where recipient = any(%s) and sent_at is not null) as heard,"
                          " (select voice_replies from place_setting limit 1) as aloud", *[addresses] * 3)
    return f"{got['said']}.{got['waiting']}.{got['heard']}.{int(bool(got['aloud']))}"


async def talk(c, addresses: list[str]) -> list[dict]:
    """What these people said and heard, oldest first. `c` is open for their tenant."""
    said = await db.rows(c, "select id, sender as who, payload ->> 'text' as text, payload ->> 'kind' as kind, payload ->> 'heard' = 'true' as heard, created_at as at,"
                            " processed_at is null as waiting from inbound where sender = any(%s)", addresses)
    heard = await db.rows(c, "select id, recipient as who, coalesce(body -> 'said', body) as body, body ->> 'text' as english, body ? 'said' as said, sent_at as at"
                             " from outbound where recipient = any(%s) and sent_at is not null", addresses)
    turns = {r["message"]: r for r in await db.rows(
        c, "select detail ->> 'message' as message, detail -> 'path' as path, detail -> 'tools' as tools, detail -> 'ms' as ms"
           " from activity where kind = 'turn'")}
    out = [{"id": f"in-{r['id']}", "who": r["who"], "mine": True, "at": r["at"], "waiting": r["waiting"], "did": _did(turns.get(r["id"])),
            "text": r["text"].partition(":")[0].capitalize() if r["kind"] == "tap" else r["text"],
            "heard": bool(r["heard"]), "tapped": r["kind"] == "tap", "photo": r["id"] if r["kind"] == "photo" else None} for r in said]
    out += [{"id": f"out-{r['id']}", "who": r["who"], "mine": False, "at": r["at"], "text": r["body"]["text"],
             "buttons": r["body"]["buttons"], "english": r["english"] if r["said"] and WORD.findall(r["body"]["text"]) != WORD.findall(r["english"]) else None} for r in heard]
    return [m | {"at": m["at"].isoformat()} for m in sorted(out, key=lambda m: m["at"])]


def _did(turn: dict | None) -> dict | None:
    """Which agents and tools worked on it: the same facts we keep for ourselves."""
    return turn and {"agents": [s for s in turn["path"] if s not in STEPS], "tools": [t["tool"] for t in turn["tools"]], "ms": turn["ms"]}
