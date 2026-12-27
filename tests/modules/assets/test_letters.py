"""Things told apart by a letter."""
import pytest

from saathi.modules.assets.rules import Asset, find, pick

LIFTS = [Asset(1, "L1", "Lift A", "tower A"), Asset(2, "L2", "Lift B", "tower B"), Asset(3, "P1", "Water pump", "basement")]


@pytest.mark.parametrize("said, ids", [("lift A work agtilla", [1]), ("lift a is not working", [1]), ("the B lift is slow", [2]), ("tower B lift band hai", [2]),
                                       ("a lift is stuck", [1, 2]), ("A lift is stuck", [1, 2]), ("lift a bit noisy", [1, 2]), ("lift I think is broken", [1, 2]), ("lift C is broken", [1, 2])])
def test_in_a_sentence(said, ids):
    assert [a.id for a in find("lift", LIFTS, said)] == ids


def test_both_are_named_and_this_is_about_one():
    assert [a.id for a in find("lift B", LIFTS, "lift A and lift B both stopped")] == [2]


@pytest.mark.parametrize("said, id", [("A", 1), ("b", 2), ("lift B", 2), ("tower A", 1), ("the b one", 2), ("a big one", None), ("haudu", None), ("both", None)])
def test_as_an_answer(said, id):
    assert getattr(pick(said, LIFTS[:2]), "id", None) == id
