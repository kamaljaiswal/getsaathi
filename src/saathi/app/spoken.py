"""On WhatsApp, the answer to a voice note also comes as a voice message, if an admin has switched that on.

The text has gone already when this begins, and the outbox knows nothing of the sound: whatever fails here, the answer is there to read.
"""
import asyncio
import logging
import time
from collections import Counter, defaultdict

from agentkit.messages import Outbound
from agentkit.storage import db, inbox
from saathi.app import aloud
from saathi.app.speaking import person_or_vendor

A_DAY = 100                      # voice messages of one place: each costs money
WITHIN = 45                      # seconds, from the text to the sound. Later it is of no use
log = logging.getLogger("saathi")


class Spoken:
    def __init__(self, channels: dict):
        self.channels = channels
        self._jobs: set[asyncio.Task] = set()
        self._turns: defaultdict[str, asyncio.Lock] = defaultdict(asyncio.Lock)     # two answers are heard in the order in which they are read
        self._made: Counter = Counter()                  # (day, tenant)

    def __call__(self, tenant: int | None, message: Outbound, source: str) -> None:
        """What the outbox calls. It does not wait."""
        if hasattr(self.channels.get(message.to.split(":", 1)[0]), "speak"):
            job = asyncio.create_task(self._safely(tenant, message, source))
            self._jobs.add(job)
            job.add_done_callback(self._jobs.discard)

    async def stop(self) -> None:
        for job in (jobs := list(self._jobs)):
            job.cancel()
        await asyncio.gather(*jobs, return_exceptions=True)

    async def _safely(self, tenant: int | None, message: Outbound, source: str) -> None:
        try:
            async with asyncio.timeout(WITHIN), self._turns[message.to]:
                await self._speak(tenant, message, source)
        except Exception as e:                           # its words may hold the message: only the kind is logged
            log.warning("a reply was not spoken: %s", type(e).__name__)

    async def _speak(self, tenant: int | None, message: Outbound, source: str) -> None:
        if not await self._wanted(message.to, source):
            return
        tenant = tenant or getattr(await person_or_vendor(None, message.to), "tenant", None)
        text = aloud.plain(message.text)
        spoken_in = aloud.language(text)
        if not tenant or not text or not spoken_in:
            return
        async with db.tx(tenant) as c:
            if not await aloud.is_on(c):
                return
        if not self._may(tenant):
            return log.warning("no more spoken replies for this place today")
        sound = await aloud.voice(text, spoken_in)
        if await self._wanted(message.to, source):       # they may have answered meanwhile: an old question must not come after it
            got = await self.channels[message.to.split(":", 1)[0]].speak(message.to, sound)
            if got.state != "accepted":
                log.warning("a reply was not spoken: %s", got.error)

    async def _wanted(self, to: str, source: str) -> bool:
        async with db.tx() as c:
            return await inbox.spoke(c, to, source)

    def _may(self, tenant: int) -> bool:
        day = int(time.time() // 86400)
        for old in [k for k in self._made if k[0] != day]:
            del self._made[old]
        self._made[day, tenant] += 1
        return self._made[day, tenant] <= A_DAY
