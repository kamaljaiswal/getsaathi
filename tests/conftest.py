"""Each test gets an empty database and a fixed day. No test talks to Sarvam, WhatsApp or a phone.

Start one with:
docker run -d --name getsaathi-test-db -e POSTGRES_PASSWORD=test -p 127.0.0.1:55440:5432 postgres:16-alpine
To run parts side by side, give each its own DB_NAME, starting with "test".
"""
import asyncio
import os
from datetime import date
from pathlib import Path

import psycopg
import pytest

ROOT = Path(__file__).parent.parent
TODAY = date(2026, 12, 28)       # a Monday
os.environ |= {"DB_HOST": os.getenv("DB_HOST", "127.0.0.1:55440"), "DB_NAME": os.getenv("DB_NAME", "test"),
               "POSTGRES_PASSWORD": os.getenv("POSTGRES_PASSWORD", "test"), "APP_DB_PASSWORD": "test", "TODAY": TODAY.isoformat()}


@pytest.fixture(scope="session")
def _database():
    from saathi.app.settings import settings
    name = os.environ["DB_NAME"]
    assert name.startswith("test")   # never wipe another one
    with psycopg.connect(settings().owner_url.rsplit("/", 1)[0] + "/postgres", autocommit=True) as c:
        if not c.execute("select 1 from pg_database where datname = %s", (name,)).fetchone():
            c.execute(f'create database "{name}"')


@pytest.fixture
def gym(_database, monkeypatch):
    """The sample gym, in tables made as the real app makes them. Gives the tenant's id."""
    from agentkit.storage import db, schema
    from saathi.app import sample, web
    monkeypatch.setattr(web, "HISTORY", False)           # a visitor's copy starts with no repairs, unless a test wants them
    from saathi.app.settings import settings
    from saathi.app.wiring import MODULES
    cfg = settings()
    with psycopg.connect(cfg.owner_url, autocommit=True) as c:
        c.execute("drop schema public cascade")
        c.execute("create schema public")
    schema.apply(cfg.owner_url, cfg.app_password, MODULES)
    db.configure(cfg.app_url, TODAY)
    return sample.load(cfg.owner_url, ROOT / "sample" / "gym.yaml", today=TODAY)


@pytest.fixture
def run():
    """run(coroutine): one event loop and one pool for each call."""
    from agentkit.storage import db

    def go(work):
        async def inside():
            await db.open_pool()
            try:
                return await work
            finally:
                await db.close_pool()
        return asyncio.run(inside())
    return go
