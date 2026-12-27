"""Do the real Sarvam models pick the right agent and tool? Needs SARVAM_API_KEY and the test database.

    python evals/run.py            9 of 10 is a pass
"""
import asyncio
import os
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import yaml

ROOT = Path(__file__).parent.parent
sys.path[:0] = [str(ROOT / "src")]
AT_ONCE = 3                      # the key allows few calls at a time


def load_key() -> None:
    """From .env, without showing it."""
    if not os.environ.get("SARVAM_API_KEY") and (ROOT / ".env").exists():
        for line in (ROOT / ".env").read_text().splitlines():
            name, _, value = line.partition("=")
            if name.strip() == "SARVAM_API_KEY":
                os.environ["SARVAM_API_KEY"] = value.strip().strip("\"'")
    if not os.environ.get("SARVAM_API_KEY"):
        sys.exit("Put SARVAM_API_KEY in .env first.")


async def main() -> int:
    from dataclasses import replace

    from langchain_core.messages import HumanMessage, SystemMessage

    from agentkit.graph import Turn
    from agentkit.mcp.policy import calls
    from agentkit.messages import Inbound
    from agentkit.storage import db
    from agentkit.sarvam.router import best
    from saathi.app import header, manner, sample, steps, vendor, wiring, words
    from saathi.app.settings import settings
    from saathi.modules import assets, guidance, people
    prefix = f"eval-{int(time.time())}"
    sample.load(settings().owner_url, ROOT / "sample" / "gym.yaml", prefix)
    await db.open_pool()
    app, slots, right = await wiring.build(), asyncio.Semaphore(AT_ONCE), 0

    async def waiting(me, name: str) -> int:
        async with db.tx(me.tenant) as c:
            return next(a.id for a in await assets.everything(c) if a.name == name)

    async def one(case: dict) -> tuple[bool, str]:
        async with slots:
            start, seen = time.time(), []
            calls.set(seen)
            want = [case["agent"]] if isinstance(case.get("agent"), str) else case.get("agent", [])
            if "vendor" in case:
                says, score = best((await app.router.decide(case["say"], {"says": vendor.SAYS}))["says"])
                return says == case["vendor"], f"{'ok  ' if says == case['vendor'] else 'MISS'} {time.time() - start:4.1f}s  {says:9} {score:<18.2f} {case['say']}"
            if "written" in case:                        # may the admin's own answer be sent for this? Part of its question, or none
                me = await people.at(f"{prefix}:suresh")
                async with db.tx(me.tenant) as c:
                    ready = {str(a.id): a.question for a in await guidance.answers(c)}
                got, score = best((await app.router.decide(case["say"], {"ready": ready | {"none": steps.NONE}}))["ready"])
                sent = ready.get(got, "none") if score >= steps.SURE else "none"
                return case["written"] in sent, f"{'ok  ' if case['written'] in sent else 'MISS'} {time.time() - start:4.1f}s  {sent[:28]:28} {case['say']}"
            if "waiting" in case:                        # a report waits for a yes: is it wrong, or is this one more?
                got = (await app.router.decide(case["say"], {"wants": app.labels, "danger": steps.DANGER, "answers": steps.ANSWERS}))["answers"]
                me = await people.at(f"{prefix}:suresh")
                turn = SimpleNamespace(me=me, message=SimpleNamespace(text=case["say"]), likely={"answers": got}, out=[],
                                       draft=SimpleNamespace(data={"asset": await waiting(me, case.get("about", "Hall AC"))}))
                about, score = await steps.correcting.about(turn), max(got.values())      # the router and the code, as in the app
                return about == case["waiting"], f"{'ok  ' if about == case['waiting'] else 'MISS'} {time.time() - start:4.1f}s  {about:9} {score:<18.2f} {case['say']}"
            got = await app.router.decide(case["say"], {"wants": app.labels, "danger": steps.DANGER, "advice": steps.ADVICE})
            danger = words.danger(case["say"]) or steps.peril_of(got, steps.MAYBE_DANGER) is not None
            if "danger" in case or danger:
                kind = steps.peril_of(got, steps.MAYBE_DANGER) or "danger"
                kind = kind if kind != "danger" else steps.peril.kind(case["say"])
                ok = danger == case.get("danger", False) and kind == case.get("kind", kind)
                return ok, f"{'ok  ' if ok else 'MISS'} {time.time() - start:4.1f}s  danger={danger!s:<6} {kind:<14} {case['say']}"
            label, score = best(got["wants"])
            held = ""
            agent, tool = (label if score >= (steps.LIKELY if label in app.agents else steps.SURE) else "general"), None
            if agent in app.agents:
                me = await people.at(f"{prefix}:suresh")
                async with db.tx(me.tenant) as c:
                    me = replace(await manner.known(c, me), turn=case["say"], said=case["say"])
                who = SystemMessage(header.write(Turn(me, Inbound(case["say"], me.address, "text", case["say"])), "", False))      # as in the app: whom it talks with
                talk = [who, HumanMessage(case["say"])]
                answer = await app.agents[agent].answer(me, talk)
                if answer.pass_to:
                    agent = answer.pass_to[0]
                    answer = await app.agents[agent].answer(me, talk)
                held = f"  [{answer.fault or 'mended'}: {answer.fault or answer.mended}]" if answer.fault or answer.mended else ""
                tool = next((c["tool"] for c in seen if c["tool"] != "desk_pass_on"), None)
            ok = agent in want and (tool in case["tool"] if isinstance(case.get("tool"), list) else tool == case.get("tool")) if "tool" in case else label in want
            return ok, f"{'ok  ' if ok else 'MISS'} {time.time() - start:4.1f}s  {agent:9} {tool or '-':18} {case['say']}{held}"

    cases = yaml.safe_load((ROOT / "evals" / "messages.yaml").read_text())
    for ok, line in await asyncio.gather(*(one(c) for c in cases)):
        right += ok
        print(line)
    print(f"\n{right} of {len(cases)}")
    await db.close_pool()
    return 0 if right >= 0.9 * len(cases) else 1


def ready() -> None:
    """The test database, made if it is not there."""
    os.environ.setdefault("DB_HOST", "127.0.0.1:55440")
    os.environ.setdefault("DB_NAME", "test_evals")
    os.environ.setdefault("POSTGRES_PASSWORD", "test")
    os.environ.setdefault("APP_DB_PASSWORD", "test")
    import psycopg

    from saathi.app import wiring
    from saathi.app.settings import settings
    name = os.environ["DB_NAME"]
    with psycopg.connect(settings().owner_url.rsplit("/", 1)[0] + "/postgres", autocommit=True) as c:
        if not c.execute("select 1 from pg_database where datname = %s", (name,)).fetchone():
            c.execute(f'create database "{name}"')
    wiring.prepare()


if __name__ == "__main__":
    load_key()
    ready()
    sys.exit(asyncio.run(main()))
