"""Another kind of place needs one file in sample/ and no code: every file there must load and take a report."""
from pathlib import Path

import pytest
import yaml

from agentkit import drafts
from agentkit.storage import db
from saathi.app import sample
from saathi.app.settings import settings
from saathi.app.wiring import MODULES
from saathi.modules import people

FILES = sorted((Path(__file__).parent.parent / "sample").glob("*.yaml"))


@pytest.mark.parametrize("file", FILES, ids=lambda f: f.stem)
def test_every_sample_place_works(gym, run, file):
    place = yaml.safe_load(file.read_text())
    tenant = sample.load(settings().owner_url, file, prefix=f"try-{file.stem}")
    drafts.register(MODULES)

    async def work():
        for asset in place["assets"]:
            person = next(p for p in place["people"] if p["role"] == "staff")
            me = await people.at(f"try-{file.stem}:{person['key']}")
            async with db.tx(tenant) as c:
                await drafts.start(c, me, "complaints.report", {"words": asset["name"], "problem": "not working at all, makes noise", "said": asset["name"] + " makes noise"})
                now = await drafts.current(c, me)
                assert now.summary and now.summary.startswith(asset["name"])
                contract = next((k for k in place["contracts"] if k["asset"] == asset["tag"] and k["ends"] >= 0), None)    # an ended paper names nobody
                assert not contract or next(v["name"] for v in place["vendors"] if v["key"] == contract["vendor"]) in now.summary
                await drafts.drop(c, me, now)
    run(work())
