"""Where LangGraph keeps each conversation between messages: only its newest state."""
import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator

import psycopg
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

log = logging.getLogger("agentkit")


def setup(owner_url: str) -> None:
    """Make or update LangGraph's tables as their owner, and let the app's role use them."""
    with PostgresSaver.from_conn_string(owner_url) as saver:
        saver.setup()
    with psycopg.connect(owner_url) as c:
        c.execute("grant select, insert, update, delete on checkpoints, checkpoint_blobs, checkpoint_writes to saathi_app")


@asynccontextmanager
async def saver(app_url: str) -> AsyncIterator[AsyncPostgresSaver]:
    """A pool, not one connection: several people write at once, and a lost connection is replaced."""
    options = {"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row}
    async with AsyncConnectionPool(app_url, min_size=1, max_size=4, open=False, kwargs=options,
                                   check=AsyncConnectionPool.check_connection) as pool:
        yield AsyncPostgresSaver(pool)


async def prune(memory: BaseCheckpointSaver, thread: str) -> None:
    """Keep the newest checkpoint only. If this fails, the person still gets their answer."""
    try:
        await memory.aprune([thread])
    except NotImplementedError:
        pass                     # the in-memory one, used in tests
    except Exception as e:
        log.warning("old checkpoints stay for now: %s", type(e).__name__)


async def forget(memory: BaseCheckpointSaver, thread: str) -> None:
    """Remove a whole conversation."""
    await memory.adelete_thread(thread)
