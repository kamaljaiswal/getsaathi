"""Puts the weekly report agent into your Sarvam account, from the files in src/saathi/modules/reports/agent.

    python scripts/report_agent.py            makes one, and prints the line for .env
    python scripts/report_agent.py <its id>   gives it the files as they are now, as a new version

The key comes from SARVAM_API_KEY. A report that is being made goes on with the version it began with.
"""
import io
import os
import sys
import zipfile
from pathlib import Path

import httpx

FILES = Path(__file__).parent.parent / "src" / "saathi" / "modules" / "reports" / "agent"
NAME, SKILL = "saathi-weekly-report", "weekly-report"
SETTINGS = {"model": "deepseekv4.1-flash-1017", "fallback": ["sarvam-105b"], "reasoning": "low", "temperature": 0.2,
            "limits": {"max_turns": 30, "max_tool_calls_per_turn": 40},
            # only its own closed computer: no web, no plans of its own, no questions back
            "builtin_tools": {"sandbox": True, "web_search": False, "code_mode": False, "todo": False, "schedules": False, "clarify": False, "subagents": False}}


def packed() -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name in ("SKILL.md", "make_report.py"):
            z.write(FILES / name, f"{SKILL}/{name}")
    return out.getvalue()


def main(agent: str = "") -> None:
    head = {"Authorization": f"Bearer {os.environ['SARVAM_API_KEY']}", "X-Panja-Origin": "managed_agents"}
    with httpx.Client(base_url="https://chat.sarvamclaw.sarvam.ai", headers=head, timeout=60) as http:
        def ask(method: str, path: str, body: dict | None = None) -> dict:
            r = http.request(method, path, json=body)
            if r.is_error:
                sys.exit(f"{method} {path}: {r.status_code} {r.text[:400]}")
            return r.json() if r.content else {}
        words = (FILES / "AGENT.md").read_text(encoding="utf-8")
        if agent:
            old = ask("GET", f"/v1/agents/{agent}/skills")
            old = old if isinstance(old, list) else old.get("data", old.get("skills", []))
            skill = next(s.get("skillId") or s["id"] for s in old if s.get("name") == SKILL)
            for name in ("SKILL.md", "make_report.py"):
                ask("PUT", f"/v1/skills/{skill}/files/{name}", {"data": (FILES / name).read_text(encoding="utf-8")})
            ask("PATCH", f"/v2/agents/{agent}", {"instructions": words})
            ask("POST", f"/v2/agents/{agent}/skill-updates/{skill}/accept")
        else:
            to = ask("POST", "/v1/skills/upload-url")
            httpx.put(to["upload"]["url"], content=packed(), timeout=60).raise_for_status()      # their file store: without our key
            skill = ask("POST", "/v2/skills", {"sourceId": to["sourceId"], "format": "zip"})["id"]
            agent = ask("POST", "/v2/agents", {"name": NAME, "instructions": words, "settings": {"version": 1, **SETTINGS}})["id"]
            ask("POST", f"/v1/agents/{agent}/skills/{skill}")
        ask("POST", f"/v2/agents/{agent}/versions", {"note": "from the repository"})
        ask("POST", f"/v2/agents/{agent}/deploy", {})
    print(f"Live. In .env:\nSARVAM_REPORT_AGENT_ID={agent}")


if __name__ == "__main__":
    main(*sys.argv[1:2])
