"""Quick decisions about a message, several in one call to Sarvam's classifier."""
import logging
import os
from typing import Protocol

import httpx

URL = "https://api.sarvam.ai/v2/systemone"
SECONDS = 10
log = logging.getLogger("agentkit")


class Router(Protocol):
    async def decide(self, text: str, questions: dict[str, dict[str, str]]) -> dict[str, dict[str, float]]:
        """For each question, how likely each of its labels is, from 0 to 1. A label's value describes it."""


def best(likely: dict[str, float]) -> tuple[str, float]:
    return max(likely.items(), key=lambda x: x[1], default=("unknown", 0.0))


class Clef:
    async def decide(self, text: str, questions: dict[str, dict[str, str]]) -> dict[str, dict[str, float]]:
        """Any failure gives no answers: the message still gets a reply from the general agent."""
        ask = {name: {"type": "choice", "instructions": "What does this message want?", "criteria": labels} for name, labels in questions.items()}
        try:
            async with httpx.AsyncClient(timeout=SECONDS) as http:
                got = await http.post(URL, headers={"api-subscription-key": os.environ["SARVAM_API_KEY"]},
                                      json={"model": "clef", "state": text, "questions": ask})
            got.raise_for_status()
            answers = got.json()["answers"]
            return {name: {label: float(p) for label, p in answers[name]["probabilities"].items() if label in labels}
                    for name, labels in questions.items()}
        except Exception as e:
            log.warning("the router failed: %s", type(e).__name__)
            return {name: {} for name in questions}
