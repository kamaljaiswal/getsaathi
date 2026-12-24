import asyncio

from agentkit.channels.console import Console, parse
from agentkit.messages import Outbound

PEOPLE = ["ravi", "suresh"]


def test_a_name_changes_who_speaks():
    assert parse("suresh> hello", PEOPLE, "ravi") == ("suresh", "hello")
    assert parse("Suresh > hello", PEOPLE, "ravi") == ("suresh", "hello")


def test_without_a_known_name_the_same_person_goes_on():
    assert parse("hello", PEOPLE, "ravi") == ("ravi", "hello")
    assert parse("it is > 50 degrees", PEOPLE, "ravi") == ("ravi", "it is > 50 degrees")


def test_a_message_is_shown_under_the_receivers_name():
    shown = []
    receipt = asyncio.run(Console(shown.append).send(Outbound("console:ravi", "Done."), "1"))
    assert receipt.state == "accepted" and "to ravi: Done." in shown[0]
