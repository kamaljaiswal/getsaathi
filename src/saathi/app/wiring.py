"""The only place that chooses the real parts and joins them. If something does not fit, the app does not start."""
import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from langgraph.checkpoint.memory import InMemorySaver

from agentkit import drafts, memory as kept
from agentkit.agent import Agent, Manifest
from agentkit.mcp import server
from agentkit.module import in_order
from agentkit.sarvam.translate import Mayura
from agentkit.storage import db, inbox, outbox, schema
from saathi.app.settings import settings
from saathi.app import morning
from saathi.app.speaking import Speaker
from saathi.modules import assets, complaints, cover, people, vendors

MODULES = (people.MODULE, vendors.MODULE, assets.MODULE, cover.MODULE, complaints.MODULE)
AGENTS = Path(__file__).parent / "agents"
log = logging.getLogger("saathi")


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
    registry = server.build(MODULES)
    manifests = [Manifest.load(f) for f in sorted(AGENTS.glob("*.yaml"))]
    agents = {m.name: Agent(m, registry, chat or sarvam_chat.model) for m in manifests}
    for agent in agents.values():
        await agent.check()
    return Conversation(registry, agents, router or sarvam_router.Clef(), memory or InMemorySaver())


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
async def running(channels: dict, chat=None, router=None, workers: int = 4, translate=None):
    """The whole app at work, until the block ends."""
    cfg = settings()
    await db.open_pool()
    try:
        async with kept.saver(cfg.app_url) as memory:
            app = await build(chat, router, memory)
            app.channels = channels
            say = Speaker(translate or Mayura())
            jobs = [asyncio.create_task(again(lambda: inbox.run_one(app.handle), 0.3)) for _ in range(workers)]
            jobs += [asyncio.create_task(again(lambda: outbox.send_one(channels, morning.lost, say), 0.2)) for _ in range(3)]
            jobs.append(asyncio.create_task(again(morning.every_place, 600)))
            try:
                yield app
            finally:
                for job in jobs:
                    job.cancel()
                await asyncio.gather(*jobs, return_exceptions=True)
    finally:
        await db.close_pool()
