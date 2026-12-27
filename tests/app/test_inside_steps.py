"""What the page says happened inside: a call begins its own steps, and only a morning is called a morning."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

PAGE = Path(__file__).parents[2] / "src/saathi/app/page/inside.js"
PEOPLE = [{"key": k, "name": n, "role": r} for k, n, r in (("ravi", "Ravi", "staff"), ("suresh", "Suresh", "manager"), ("fitworld", "FitWorld", "vendor"))]
TOLD = [{"who": "suresh", "at": "2", "mine": False, "text": "Ravi reported a fault"}, {"who": "fitworld", "at": "3", "mine": False, "text": "Which day can you come?"}]


def steps(talk, calls, morning):
    if not shutil.which("node"):
        pytest.skip("node is not here")
    ask = f"{PAGE.read_text()}\nconsole.log(JSON.stringify(linesOf({json.dumps(talk)}, {json.dumps(PEOPLE)}, {json.dumps(calls)}, {json.dumps(morning)}).map((l) => l.what)));"
    return json.loads(subprocess.run(["node", "-e", ask], capture_output=True, text=True, check=True).stdout)


def test_a_call_comes_before_what_followed_it():
    got = steps(TOLD, [{"key": "ravi", "at": ""}], False)
    assert got[:2] == ["A call comes in", "Who is calling? Ravi"]
    assert got[-2:] == ["Suresh is told", "FitWorld is told"]
    assert not any("morning" in line for line in got)


def test_a_call_after_a_message_is_told_after_it():
    got = steps(TOLD[:1], [{"key": "suresh", "at": "2"}], False)
    assert got[:3] == ["Suresh is told", "A call comes in", "Who is calling? Suresh"]


def test_only_a_morning_is_a_morning():
    assert steps(TOLD[:1], [], True) == ["Every morning, dates are checked"]
    assert steps(TOLD[:1], [], False) == ["Suresh is told"]
