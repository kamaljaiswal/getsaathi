"""Waiting for a model: what is worth another try, and asking twice when one is stuck."""
import asyncio
from typing import Callable

BUSY = (429, 503)                # the only failures worth another try
WAITS = (1, 3, 5)                # seconds before each: the key is shared by all who write at the same time
SLOW = 8                         # seconds: nearly every answer is there by now. This one is stuck, so the same is asked again beside it


async def soon(ask: Callable, again: Callable):
    """The first good answer. `again` starts beside `ask` if that is stuck: a model only finds words, so two do no harm."""
    going = {asyncio.ensure_future(ask())}
    try:
        done, going = await asyncio.wait(going, timeout=SLOW)
        if not done:
            going.add(asyncio.ensure_future(again()))
        while True:
            for one in done:
                if not one.exception() or not going:
                    return one.result()
            done, going = await asyncio.wait(going, return_when=asyncio.FIRST_COMPLETED)
    finally:
        for one in going:
            one.cancel()


def status(e: BaseException | None) -> int | None:
    """The HTTP status, which may be on the error that caused this one."""
    while e is not None:
        if code := getattr(e, "status_code", None):
            return code
        e = e.__cause__
    return None
