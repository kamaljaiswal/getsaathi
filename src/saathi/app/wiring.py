"""The only place that chooses the real parts and joins them. If something does not fit, the app does not start."""
import asyncio
import importlib
import logging
import pkgutil
from contextlib import asynccontextmanager
from dataclasses import replace
from pathlib import Path

from langgraph.checkpoint.memory import InMemorySaver

from agentkit import drafts, memory as kept
from agentkit.agent import Agent, Manifest
from agentkit.mcp import server
from agentkit.sarvam.embed import Gemma
from agentkit.module import in_order
from agentkit.sarvam.translate import Translator
from agentkit.storage import db, inbox, outbox, schema
import saathi.modules
from saathi.app.settings import settings
from saathi.app import morning, reporter, truth
from saathi.app.speaking import Speaker
from saathi.app.spoken import Spoken
from saathi.modules import guidance

# Every folder in saathi/modules is a module. Nothing lists them: a new one plugs in by being there.
MODULES = tuple(in_order(tuple(importlib.import_module(f"saathi.modules.{f.name}").MODULE for f in pkgutil.iter_modules(saathi.modules.__path__))))
OWN = ("greeting", "off_topic")     # the router's own labels: no agent may be called so
AGENTS = Path(__file__).parent / "agents"
log = logging.getLogger("saathi")


def desks(manifests: list[Manifest]) -> dict[str, str]:
    """Each agent's name and what it is for. The app does not start if they do not fit together."""
    names = [m.name for m in manifests]
    if len(set(names)) != len(names) or set(names) & set(OWN):
        raise RuntimeError(f"agent names must differ from each other and from {', '.join(OWN)}")
    for what in ("unsure", "danger"):
        if sum(what in m.takes for m in manifests) != 1:
            raise RuntimeError(f"exactly one agent must take: {what}")
    return {m.name: m.wants for m in manifests}


def prepare() -> None:
    """Make or update the tables. Run once at the start, as their owner."""
    cfg = settings()
    schema.apply(cfg.owner_url, cfg.app_password, MODULES)
    kept.setup(cfg.owner_url)
    db.configure(cfg.app_url, cfg.fixed_today)


async def build(chat=None, router=None, memory=None):
    """The conversation, ready to handle messages. Tests give it scripted parts; without them it uses Sarvam."""
    from agentkit.sarvam import chat as sarvam_chat, router as sarvam_router
    from saathi.app.steps import Conversation
    in_order(MODULES)
    drafts.register(MODULES)
    rules = (AGENTS / "rules.md").read_text(encoding="utf-8").strip()     # the same for every agent, so written once
    manifests = [replace(m, prompt=f"{m.prompt}\n\n{rules}") for m in (Manifest.load(f) for f in sorted(AGENTS.glob("*.yaml")))]
    registry = server.build(MODULES, desks(manifests))
    await server.check(registry)
    agents = {m.name: Agent(m, registry, (lambda name: chat()) if chat else sarvam_chat.model, truth.review) for m in manifests}
    for agent in agents.values():
        await agent.check()
    return Conversation(registry, agents, router or sarvam_router.Decisions(), memory or InMemorySaver())


async def again(step, idle: float) -> None:
    """Do the step for as long as there is work; look again after a short rest."""
    while True:
        try:
            if await step():
                continue
        except Exception:
            log.exception("a worker failed; it goes on")
        await asyncio.sleep(idle)


@asynccontextmanager
async def running(channels: dict, chat=None, router=None, workers: int = 4, translate=None, embed=None):
    """The whole app at work, until the block ends."""
    cfg = settings()
    await db.open_pool()
    guidance.meaning.use(embed or (Gemma() if cfg.has_sarvam_key else None))
    try:
        async with kept.saver(cfg.app_url) as memory:
            app = await build(chat, router, memory)
            app.channels = channels
            say, aloud = Speaker(translate or Translator()), Spoken(channels)
            jobs = [asyncio.create_task(again(lambda: inbox.run_one(app.handle), 0.3)) for _ in range(workers)]
            jobs += [asyncio.create_task(again(lambda: outbox.send_one(channels, morning.lost, say, aloud), 0.2)) for _ in range(3)]
            phones = {name: channel for name, channel in channels.items() if name != "web"}      # one of each never waits behind a visitor
            jobs.append(asyncio.create_task(again(lambda: inbox.run_one(app.handle, real=True), 0.3)))
            jobs.append(asyncio.create_task(again(lambda: outbox.send_one(phones, morning.lost, say, aloud), 0.2)))
            jobs.append(asyncio.create_task(again(morning.every_place, 600)))
            if cfg.report_agent and cfg.has_sarvam_key:
                jobs += [asyncio.create_task(again(reporter.step, 3)), asyncio.create_task(again(reporter.mondays, 600))]
            try:
                yield app
            finally:
                for job in jobs:
                    job.cancel()
                await asyncio.gather(*jobs, return_exceptions=True)
                await aloud.stop()
    finally:
        guidance.meaning.use(None)
        await db.close_pool()
