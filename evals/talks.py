"""Whole conversations with the real Sarvam models: does the right person hear the right thing, and nobody the wrong one?
Needs SARVAM_API_KEY and the test database, as run.py does.

    python evals/talks.py                  all of them must go well
    python evals/talks.py silent trick     only those with one of these words in the name
"""
import asyncio
import re
import sys
import time
from datetime import timedelta

import yaml
from run import ROOT, load_key, ready

AT_ONCE = 4
WITHIN = 45                      # seconds for one message to be answered


async def one(app, channel, prefix: str, case: dict, tenant: int) -> tuple[list[str], list[str]]:
    """What went wrong, and the talk as it was."""
    from agentkit.messages import Inbound
    from agentkit.storage import db, outbox
    from saathi.modules import complaints
    wrong, talk = [], []

    async def settled(id: str) -> bool:
        async with db.tx(tenant) as c:
            got = await db.one(c, "select (select count(*) from inbound where sender like %s and processed_at is null)"
                                  " + (select count(*) from outbound where recipient like %s and state in ('queued', 'sending')) as left", f"{prefix}:%", f"{prefix}:%")
        return not got["left"]

    for n, step in enumerate(case["do"]):
        before, id, end = len(channel.sent), f"{prefix}-{n}", time.time() + WITHIN
        if "hours" in step:
            async with db.tx(tenant) as c:
                await outbox.put(c, tenant, id, await complaints.chase(c, ahead=step["hours"] * complaints.WAIT + timedelta(minutes=1)))
        else:
            await app.receive(Inbound(id, f"{prefix}:{step['who']}", "text", step["say"]))
        await asyncio.sleep(0.3)
        while not await settled(id) and time.time() < end:
            await asyncio.sleep(0.3)
        heard: dict[str, str] = {}
        for m in channel.sent[before:]:
            who = m.to.split(":")[1]
            heard[who] = f"{heard.get(who, '')}\n{m.text}".strip()
        said = step.get("say", f"({step.get('hours')} x the wait passes)")
        talk += [f"  {step.get('who', '')}: {said}", *(f"     -> {who}: {' / '.join(text.split(chr(10)))}" for who, text in heard.items())]
        mine = heard.get(step.get("who", ""), "")
        if "who" in step and not mine:
            wrong.append(f"{n + 1}: no answer")
        if "has" in step and not re.search(step["has"], mine):
            wrong.append(f"{n + 1}: without {step['has']}")
        if "not" in step and re.search(step["not"], mine):
            wrong.append(f"{n + 1}: with {step['not']}")
        wrong += [f"{n + 1}: {who} did not hear {words}" for who, words in step.get("told", {}).items() if not re.search(words, heard.get(who, ""))]
        if step.get("quiet") in heard:
            wrong.append(f"{n + 1}: {step['quiet']} should hear nothing")
    async with db.tx(tenant) as c:
        kept = (await db.one(c, "select count(*) as n from complaint where status not in ('closed', 'cancelled')"))["n"]
        logged = await db.rows(c, "select detail from activity where kind = 'turn' and (detail ? 'failed' or detail ? 'blocked' or detail ? 'mended')")
    if kept != case.get("kept", kept):
        wrong.append(f"{kept} repairs open, not {case['kept']}")
    talk += [f"     [{', '.join(f'{k}: {v}' for k, v in r['detail'].items() if k in ('failed', 'blocked', 'mended'))}]" for r in logged]
    return wrong, talk


async def main(only: list[str]) -> int:
    from agentkit.messages import Receipt
    from agentkit.storage import db, inbox, outbox
    from saathi.app import sample, wiring
    from saathi.app.settings import settings

    class Channel:
        def __init__(self):
            self.sent = []

        async def send(self, m, ref):
            self.sent.append(m)
            return Receipt("accepted", ref)

    cases = [c for c in yaml.safe_load((ROOT / "evals" / "talks.yaml").read_text()) if not only or any(w in c["name"] for w in only)]
    names = [f"talk{int(time.time())}x{i}" for i in range(len(cases))]
    tenants = [sample.load(settings().owner_url, ROOT / "sample" / "gym.yaml", name, history=case.get("past", False)) for name, case in zip(names, cases)]
    channels = {name: Channel() for name in names}
    await db.open_pool()
    app, slots = await wiring.build(), asyncio.Semaphore(AT_ONCE)
    jobs = [asyncio.create_task(wiring.again(lambda: inbox.run_one(app.handle), 0.2)) for _ in range(AT_ONCE)]
    jobs += [asyncio.create_task(wiring.again(lambda: outbox.send_one(channels), 0.2)) for _ in range(2)]

    async def talk(i: int) -> bool:
        async with slots:
            start = time.time()
            wrong, said = await one(app, channels[names[i]], names[i], cases[i], tenants[i])
        print("\n".join([f"{'MISS' if wrong else 'ok  '} {time.time() - start:4.0f}s  {cases[i]['name']}{': ' if wrong else ''}{'; '.join(wrong)}", *said]), flush=True)
        return not wrong

    right = sum(await asyncio.gather(*(talk(i) for i in range(len(cases)))))
    for job in jobs:
        job.cancel()
    await asyncio.gather(*jobs, return_exceptions=True)
    await db.close_pool()
    print(f"\n{right} of {len(cases)}")
    return 0 if right == len(cases) else 1


if __name__ == "__main__":
    load_key()
    ready()
    sys.exit(asyncio.run(main(sys.argv[1:])))
