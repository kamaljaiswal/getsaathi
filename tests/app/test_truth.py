"""No number or date that nobody gave goes out, and an agent may correct itself once."""
import pytest
from langchain_core.messages import AIMessage
from test_agents import built
from test_steps import Talk

from agentkit.sarvam.scripted import ScriptedChat
from agentkit.storage import db
from saathi.app import phrases, truth

KNOWN = "Treadmill 3 (T3): warranty with FitWorld until 29 June 2027, except the belt. Spent: Rs 12,000. Visit on 2 July 2027 at 11:30 am. Renewed 2026-12-05."


@pytest.mark.parametrize("text", [
    "Treadmill 3 is under warranty until 29 June 2027.", "until June 29, 2027", "until June 2027", "Rs 12000 was spent", "Rs 12,000.00 was spent",
    "2 July ko 11:30 baje aayenge", "ट्रेडमिल ३ की वारंटी २९ जून 2027 तक है", "ಟ್ರೆಡ್‌ಮಿಲ್ 3 ವಾರಂಟಿ 29 ಜೂನ್ 2027 ರವರೆಗೆ", "It was renewed on 5 December 2026.",
    "1. Treadmill 3\n4. FitWorld", "You may ask FitWorld.", "It is by the door."])
def test_what_is_on_record_may_be_said(text):
    assert truth.strange(text, KNOWN) == []


@pytest.mark.parametrize("text, what", [
    ("until 30 June 2027", "30 month 6"), ("until 29 June 2028", "2028"), ("until 29 July 2027", "29 month 7"), ("29 जुलाई 2027 तक", "29 month 7"),
    ("Rs 1,200 was spent", "1200"), ("₹१२०० खर्च हुए", "1200"), ("It broke 7 times.", "7"), ("They come at 4 pm.", "4"), ("It cost 12.5 thousand.", "12.5")])
def test_what_nobody_gave_is_found(text, what):
    assert what in truth.strange(text, KNOWN)


def test_each_fault_is_told_apart():
    what = lambda text, *tools: (f := truth.review(text, tools, KNOWN)) and f.what  # noqa: E731
    assert what("It is safe to use, 99 people do.") == truth.SAFE
    assert what("I have told FitWorld.") == truth.DONE
    assert what("It ends on 1 May 2031.") == truth.NUMBERS
    assert what("It ends on 29 June 2027.") is None
    assert all(truth.SAY[f] for f in (truth.SAFE, truth.DONE, truth.NUMBERS))


class Says(ScriptedChat):
    lines: list
    asked: list = []

    def bind_tools(self, tools, **kwargs):
        return self

    def _reply(self, messages):
        self.asked.append(messages)
        line = self.lines[min(len(self.asked), len(self.lines)) - 1]
        return line if isinstance(line, AIMessage) else AIMessage(line)


CHECK = AIMessage("", tool_calls=[{"name": "cover_check", "args": {"words": "hall ac"}, "id": "1"}])


async def say(tenant, *lines):
    app = await built()
    model = Says(rules=[], lines=[CHECK, *lines], asked=[])
    app.agents["general"].model = lambda name: model
    got = await Talk(app).say("is the hall ac under amc?", "ravi")
    async with db.tx(tenant) as c:
        [r] = await db.rows(c, "select detail from activity where kind = 'turn'")
    return got, r["detail"] | {"asked": len(model.asked)}


def test_a_wrong_date_is_put_right_before_anybody_reads_it(gym, run):
    async def work():
        got, kept = await say(gym, "The AMC of the hall AC ends on 3 March 2031.", "The hall AC has an AMC with CoolCare.")
        assert got == ["The hall AC has an AMC with CoolCare."]
        assert kept["mended"] == truth.NUMBERS and "blocked" not in kept and "2031" not in str(kept)
    run(work())


def test_a_wrong_date_said_twice_is_never_sent(gym, run):
    async def work():
        got, kept = await say(gym, "It ends on 3 March 2031.", "It ends on 4 March 2031.")
        assert got == [phrases.NOT_SURE] and kept["blocked"] == truth.NUMBERS and kept["asked"] == 3
    run(work())


def test_a_false_done_gets_one_more_try(gym, run):
    async def work():
        got, kept = await say(gym, "I have told CoolCare.", "The hall AC has an AMC with CoolCare.")
        assert got == ["The hall AC has an AMC with CoolCare."] and kept["mended"] == truth.DONE
    run(work())
