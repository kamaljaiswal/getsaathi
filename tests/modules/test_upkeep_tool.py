"""What the chat knows of regular service."""
import pytest
from test_tools import ask  # noqa: F401


@pytest.mark.parametrize("who", ["ravi", "suresh"])
def test_what_is_overdue_and_what_comes(ask, who):  # noqa: F811
    got = ask(who, "upkeep_due", extra=["upkeep_due"])
    assert "Exercise bike 1: regular service, every 3 months, overdue by 4 days" in got and "Treadmill 1: regular service, every 6 months, due on" in got
    assert "Treadmill 3" not in got and "Treadmill 3" in ask(who, "upkeep_due", extra=["upkeep_due"], days=200)


def test_one_of_them(ask):  # noqa: F811
    assert "Days left: 10" in ask("ravi", "upkeep_due", extra=["upkeep_due"], words="T1") and "no regular service" in ask("ravi", "upkeep_due", extra=["upkeep_due"], words="leg press")
    assert "Which one" in ask("ravi", "upkeep_due", extra=["upkeep_due"], words="treadmill") and "I found no" in ask("ravi", "upkeep_due", extra=["upkeep_due"], words="rocket")
