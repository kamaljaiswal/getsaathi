import pytest

from saathi.modules.complaints.rules import vague


@pytest.mark.parametrize("said", ["laptop 11 on nahi ho raha", "T3 on aagtilla", "it is not on"])
def test_not_on_says_what_is_wrong(said):
    assert not vague(said, "Laptop 11 T3")


@pytest.mark.parametrize("said", ["problem on T3", "T3 theek nahi hai"])
def test_only_that_it_is_bad(said):
    assert vague(said, "Laptop 11 T3")
