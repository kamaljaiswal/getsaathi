from datetime import date, timedelta

from agentkit.storage import db
from saathi.modules import assets, cover
from saathi.modules.cover import Contract, lapsed, phrase
from saathi.modules.cover.rules import choose
from saathi.modules.vendors import Vendor

TODAY = date(2026, 12, 28)
ACME, BEST = Vendor(1, "Acme", "x:1", "en", True, False), Vendor(2, "Best", "x:2", "en", True, False)


def paper(vendor=1, kind="warranty", days=184, parts=None, rest=True, exclusions=None, id=1):
    return Contract(id, 1, vendor, kind, None, TODAY + timedelta(days=days), parts or {}, rest, exclusions)


def decided(part, *papers):
    d = choose(list(papers), {1: ACME, 2: BEST}, part, TODAY)
    return d.answer, d.vendor and d.vendor.name, phrase(d, part)


def test_covered():
    assert decided(None, paper(parts={"belt": False})) == (
        "covered", "Acme", "It is under Acme's warranty until 30 June 2027, except the belt.")
    assert decided("the motors", paper(parts={"motor": True}, rest=None))[2] == "It is under Acme's warranty until 30 June 2027, and that includes the motor."
    assert decided(None, paper(days=400))[2] == "It is under Acme's warranty until 1 February 2028."


def test_a_part_left_out_goes_to_the_amc():
    warranty, amc = paper(parts={"belt": False}), paper(2, "amc", id=2)
    assert decided("belt", warranty, amc)[:2] == ("covered", "Best") and decided(None, warranty, amc)[:2] == ("covered", "Acme")
    answer, vendor, words = decided("belt", warranty)
    assert (answer, words) == ("none", "It is under Acme's warranty until 30 June 2027, but that does not include the belt.")
    assert decided("screen", paper(parts={"motor": True}, rest=False))[0] == "none"


def test_unsure_says_who_comes_and_that_it_may_cost():
    for part, p in ((None, paper(rest=None)), ("screen", paper(rest=None)), (None, paper(parts={"motor": True}, rest=False)),
                    ("rubber mat", paper(exclusions="rubber and plastic parts"))):
        answer, vendor, words = decided(part, p)
        assert answer == "unsure" and "Acme will have to come" in words and "charge" in words and "free" not in words


def test_two_that_cover_it_equally():
    d = choose([paper(1, "amc"), paper(2, "amc", id=2)], {1: ACME, 2: BEST}, None, TODAY)
    assert d.answer == "choose" and set(d.options) == {ACME, BEST} and "Acme" in phrase(d, None)
    assert decided(None, paper(1, days=20), paper(1, days=184, id=2))[0] == "covered"      # one vendor, two papers


def test_none():
    assert decided(None) == ("none", None, "I found no warranty or AMC for it.")


def test_from_the_database(gym, run):
    async def work():
        async with db.tx(gym) as c:
            by_tag = {a.tag: a.id for a in await assets.everything(c)}
            d = await cover.decide(c, by_tag["T3"], None)
            assert (d.answer, d.vendor.name, phrase(d, None)) == (
                "covered", "FitWorld", "It is under FitWorld's warranty until 30 June 2027, except the belt.")
            assert (await cover.decide(c, by_tag["T3"], "belt")).answer == "none"
            assert (await cover.decide(c, by_tag["W1"], None)).answer == "none"
            assert [k.asset for k in await cover.ending(c, 30)] == [by_tag["AC1"]] and by_tag["MS1"] in [k.asset for k in await cover.ending(c, 500)]
            await c.execute("update contract set ends = %s where asset = %s", (TODAY, by_tag["AC1"]))
            assert (await cover.decide(c, by_tag["AC1"], None)).answer == "covered"       # its last day still counts
            await c.execute("update contract set ends = %s where asset = %s", (TODAY - timedelta(days=1), by_tag["AC1"]))
            assert (await cover.decide(c, by_tag["AC1"], None)).answer == "none"
    run(work())


def test_one_that_ended_is_named_not_forgotten():
    old = paper(1, days=-90)
    d = lapsed(choose([], {}, None, TODAY), [old], {ACME.id: ACME}, TODAY)
    assert (d.answer, d.contract) == ("none", None) and phrase(d, None).startswith("Acme's warranty ended on ")
