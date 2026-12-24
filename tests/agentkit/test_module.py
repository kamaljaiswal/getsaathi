import pytest

from agentkit.module import Module, in_order


def named(modules):
    return [m.name for m in in_order(modules)]


def test_needed_modules_come_first():
    assert named((Module("c", ".", ("b",)), Module("b", ".", ("a",)), Module("a", "."))) == ["a", "b", "c"]


@pytest.mark.parametrize("modules, why", [
    ((Module("a", ".", ("gone",)),), "not there"),
    ((Module("a", ".", ("b",)), Module("b", ".", ("a",))), "circle"),
    ((Module("a", "."), Module("a", ".")), "same name")])
def test_a_wrong_set_does_not_start(modules, why):
    with pytest.raises(RuntimeError, match=why):
        in_order(modules)
