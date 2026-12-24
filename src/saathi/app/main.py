"""The web side. Today: is it alive? The web chat and WhatsApp join it later."""
from contextlib import asynccontextmanager

from fastapi import FastAPI

from agentkit.storage import db
from saathi.app import wiring


@asynccontextmanager
async def lifespan(app: FastAPI):
    wiring.prepare()
    async with wiring.running({}):
        yield


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/health")
async def health() -> dict:
    async with db.tx() as c:
        await c.execute("select 1")
    return {"ok": True}
