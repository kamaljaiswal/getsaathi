"""The web side: the page, WhatsApp, and "is it alive?"."""
import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI

from agentkit import quiet
from agentkit.channels.web import Web
from agentkit.channels.whatsapp import NAME, WhatsApp
from agentkit.storage import db
from saathi.app import aloud, calls, checks, costs, front, guidance, later, notes, panel, reports, signin, team, voice, voice_report, web, webhook, wiring
from saathi.app.limits import BodyLimit
from saathi.app.settings import settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    quiet.install()
    cfg = settings()
    wiring.prepare()
    channels, app.state.whatsapp = {"web": Web()}, None
    if cfg.whatsapp:
        channels[NAME] = app.state.whatsapp = WhatsApp(cfg.whatsapp_token, cfg.whatsapp_number, cfg.whatsapp_allowed)
    async with wiring.running(channels) as app.state.talk:
        cleaning = asyncio.create_task(wiring.again(lambda: web.clean(app.state.talk.memory), 3600))
        try:
            yield
        finally:
            cleaning.cancel()


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(BodyLimit)
app.include_router(web.router)
app.include_router(webhook.router)
app.include_router(signin.router)
app.include_router(panel.router)
app.include_router(team.router)
app.include_router(guidance.router)
app.include_router(costs.router)
app.include_router(checks.router)
app.include_router(reports.router)
app.include_router(voice.router)
app.include_router(voice_report.router)
app.include_router(calls.router)
app.include_router(notes.router)
app.include_router(aloud.router)
app.include_router(later.router)
app.include_router(front.router)


@app.get("/health")
async def health() -> dict:
    async with db.tx() as c:
        await c.execute("select 1")
    return {"ok": True}
