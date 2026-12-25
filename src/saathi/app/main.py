"""The web side: the page, WhatsApp, and "is it alive?"."""
import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI

from agentkit import quiet
from agentkit.channels.web import Web
from agentkit.channels.whatsapp import NAME, WhatsApp
from agentkit.storage import db
from saathi.app import web, webhook, wiring
from saathi.app.settings import settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    quiet.install()
    cfg = settings()
    wiring.prepare()
    channels = {"web": Web()}
    if cfg.whatsapp:
        channels[NAME] = WhatsApp(cfg.whatsapp_token, cfg.whatsapp_number, cfg.whatsapp_allowed)
    async with wiring.running(channels) as app.state.talk:
        cleaning = asyncio.create_task(wiring.again(lambda: web.clean(app.state.talk.memory), 3600))
        try:
            yield
        finally:
            cleaning.cancel()


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.include_router(web.router)
app.include_router(webhook.router)


@app.get("/health")
async def health() -> dict:
    async with db.tx() as c:
        await c.execute("select 1")
    return {"ok": True}
