from typing import Protocol

from agentkit.messages import Outbound, Receipt


class Channel(Protocol):
    """One way of reaching people. Its name is the first part of an address."""

    async def send(self, message: Outbound, ref: str) -> Receipt: ...
