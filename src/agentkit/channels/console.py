"""A chat in the terminal, where one person can play everybody: "ravi> it is not starting"."""
from agentkit.messages import Outbound, Receipt


def parse(line: str, people: list[str], now: str) -> tuple[str, str]:
    """Who speaks, and what they say. A line without a name is from whoever spoke last."""
    name, mark, text = line.partition(">")
    name = name.strip().lower()
    return (name, text.strip()) if mark and name in people else (now, line.strip())


class Console:
    def __init__(self, write=print):
        self.write = write

    async def send(self, message: Outbound, ref: str) -> Receipt:
        self.write(f"\n   Saathi to {message.to.split(':', 1)[1]}: {message.text}")
        return Receipt("accepted", ref)
