"""Runs a workflow of Sarvam Document AI on one paper: it says what kind it is and reads its fields."""
import asyncio
import json
import os
import uuid

import httpx

from agentkit.sarvam.documents import SECONDS, URL, Unreadable

MORE = 2 * SECONDS               # a workflow does more than one job


async def read(flow: str, environment: str, name: str, raw: bytes, kind: str, transport=None) -> dict:
    """The fields it found, each a list. `case_ref` is random: nothing about the person or the place goes with the paper."""
    what = {"environment": environment, "case": {"case_ref": uuid.uuid4().hex}}
    async with httpx.AsyncClient(base_url=URL, timeout=30, transport=transport,
                                 headers={"api-subscription-key": os.environ["SARVAM_API_KEY"]}) as http:
        try:
            run = await http.post(f"/flows/{flow}/runs", data={"request": json.dumps(what)}, files={"file": (name, raw, kind)})
            run.raise_for_status()
            id = run.json()["flow_run_id"]
            async with asyncio.timeout(MORE):
                while (got := await http.get(f"/flow-runs/{id}/result")).status_code == 409:      # not ended yet
                    await asyncio.sleep(min(float(got.headers.get("Retry-After", "3")), 10))
            got.raise_for_status()
            return got.json()["data"]
        except TimeoutError:
            raise Unreadable("took too long") from None
        except (httpx.HTTPError, KeyError, ValueError) as e:
            raise Unreadable(type(e).__name__) from None
