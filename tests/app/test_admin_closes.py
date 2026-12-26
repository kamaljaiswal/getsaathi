"""An admin says by themselves that it works, and is asked what the vendor charged."""
import pytest
from test_steps import saved
from test_vendor import told


@pytest.mark.parametrize("answers, amount", [(("1500",), 1500), (("no",), 0), (("yes", "1,200"), 1200), (("I don't know",), None)])
def test_the_answer_closes_it(gym, run, answers, amount):
    """It failed: "I could not do this. Please send it again."."""
    async def work():
        t = await told(gym)
        assert "Did FitWorld charge anything?" in (await t.say("treadmill 3 is working", who="suresh"))[-1]
        for text in answers:
            await t.say(text, who="suresh")
        [one] = await saved(gym)
        assert (one["status"], one["amount"]) == ("closed", amount)
    run(work())
