"""Statistics are counted by code, whole, and nobody sees what is not theirs."""
import re
from datetime import date

import pytest
from test_tools import ask, in_db  # noqa: F401

from saathi.modules.complaints.days import find_time, hour
from saathi.modules.stats.periods import period

DAY = date(2026, 12, 28)


@pytest.mark.parametrize("said, start, end", [
    ("this month", date(2026, 12, 1), DAY), ("last month", date(2026, 11, 1), date(2026, 11, 30)), ("this year", date(2026, 1, 1), DAY), ("in November", date(2026, 11, 1), date(2026, 11, 30)),
    ("last 30 days", date(2026, 11, 29), DAY), ("past 2 months", date(2026, 10, 28), DAY), ("this financial year", date(2026, 4, 1), DAY), ("last financial year", date(2025, 4, 1), date(2026, 3, 31)),
    ("this week", DAY, DAY), ("last week", date(2026, 12, 21), date(2026, 12, 27)), ("this quarter", date(2026, 10, 1), DAY), ("2025", date(2025, 1, 1), date(2025, 12, 31)), ("", date.min, DAY)])
def test_periods(said, start, end):
    assert period(said, DAY)[:2] == (start, end)


def test_a_period_is_never_guessed_and_january_has_a_month_before():
    assert period("since the monsoon", DAY) is None and period("last 99999 days", DAY) is None and period("last 0 days", DAY) is None
    assert period("last month", date(2027, 1, 9))[:2] == (date(2026, 12, 1), date(2026, 12, 31))
    assert period("december", date(2027, 1, 9))[:2] == (date(2026, 12, 1), date(2026, 12, 31))


@pytest.mark.parametrize("said, at", [("tomorrow at 11", "11 am"), ("at 4 on Tuesday", "4 pm"), ("Tuesday at 4", "4 pm"), ("by 11.", "11 am"), ("at 11 or 12", None), ("at 11 January", None), ("at 500", None), ("at 11 main road", None)])
def test_an_hour_after_at(said, at):
    got = find_time(said)
    assert (got and hour(got)) == at


async def history(c):
    for tag, problem, vendor, status, made, done, paid in (("T1", "belt slips", "FitWorld", "closed", "2026-12-02", "2026-12-05", 1500), ("T1", "loud noise", "FitWorld", "closed", "2026-05-02", "2026-05-04", 700),
                                                           ("T2", "display off", "FitWorld", "told", "2026-12-20", None, None), ("AC1", "leaking", "CoolCare", "cancelled", "2026-12-21", None, None)):
        await c.execute("insert into complaint (tenant, asset, problem, raised_by, vendor, status, created_at, closed_at, amount) select a.tenant, a.id, %s, p.id, v.id, %s, %s, %s, %s"
                        " from asset a, person p, vendor v where a.tag = %s and p.name = 'Suresh' and v.name = %s", (problem, status, made, done, paid, tag, vendor))


def test_an_admin_asks(gym, run, ask):  # noqa: F811
    in_db(run, gym, history)
    more = {"stats_assets", "stats_repairs", "stats_life", "complaints_cost"}
    all_ = ask("suresh", "stats_assets", extra=more)
    assert "18 assets on record" in all_ and "total Rs 923,000" in all_ and "Cardio: 6" in all_ and "With neither: 11, of which 4" in all_
    assert ask("suresh", "stats_assets", extra=more, keeper="Ravi").startswith("13 assets (kept by Ravi)")
    assert ask("suresh", "stats_assets", extra=more, category="cardio machines").startswith("6 assets")
    assert ask("suresh", "stats_assets", extra=more, only="cover ended").startswith("4 assets")
    assert "On record are: Building" in ask("suresh", "stats_assets", extra=more, category="kitchen")
    month = ask("suresh", "stats_repairs", extra=more, when="this month")
    assert "reported this month (December 2026): 2." in month and "closed this month (December 2026): 1, and Rs 1,500" in month and "Open now: 1." in month and "FitWorld: 1" in month
    year = ask("suresh", "stats_repairs", extra=more, when="this year")
    assert "reported this year (2026): 3." in year and "Rs 2,200" in year and "Treadmill 1, 2 times" in year
    assert "Closed by vendor this year (2026): FitWorld: 2, paid Rs 2,200." in year
    assert "do not understand the period" in ask("suresh", "stats_repairs", extra=more, when="since the monsoon")
    one = ask("suresh", "stats_life", extra=more, machine="treadmill 1")
    assert "SAMPLE-T1001" in one and "RunWell R7" in one and "Nobody has checked it yet" in one and "Repaired by FitWorld: belt slips (Rs 1,500)" in one and "Bought from Metro Supplies (Rs 85,000)" in one
    assert "All 18 together: Rs 923,000" in ask("suresh", "complaints_cost", extra=more)


def test_staff_see_no_money_and_not_what_others_reported(gym, run, ask):  # noqa: F811
    in_db(run, gym, history)
    more = {"stats_assets", "stats_repairs", "stats_life"}
    for said in (ask("ravi", "stats_assets", extra=more), ask("ravi", "stats_life", extra=more, machine="treadmill 1")):
        assert "Rs " not in said and "belt slips" not in said and "Metro" not in said
    assert "SAMPLE-T1001" in ask("ravi", "stats_life", extra=more, machine="T1") and ask("ravi", "stats_assets", extra=more, keeper="me").startswith("13 assets")
    with pytest.raises(Exception):
        ask("ravi", "stats_repairs", extra=more)


def test_oldest_and_newest_are_told_to_everybody_without_a_price(gym, run, ask):  # noqa: F811
    more = {"stats_assets"}
    for who in ("suresh", "ravi"):
        said = ask(who, "stats_assets", extra=more)
        [line] = [x for x in said.splitlines() if x.startswith("Oldest")]
        old, new = line.split(" Newest, bought last: ")
        assert old.startswith("Oldest, bought first: Leg press on ") and old.endswith("and 2 more on that same day.")     # four came on one day
        assert new.startswith("Gym balls and bands on ") and "CCTV camera on " in new and "Rs" not in line and "not recorded" not in line
        assert "Oldest, bought first: Cross trainer on " in ask(who, "stats_assets", extra=more, category="cardio")
        for only in ("covered", "without cover", "cover ended", "never covered"):
            assert "ought" not in ask(who, "stats_assets", extra=more, only=only).split("\nThese numbers")[0]                  # a plain list


def test_a_missing_purchase_day_is_told(gym, run, ask):  # noqa: F811
    async def forget(c, but=()):
        await c.execute("update asset set bought = null where category = 'Cardio' and not tag = any(%s)", (list(but),))
    more = {"stats_assets"}
    in_db(run, gym, lambda c: forget(c, ("T1", "T3")))
    said = ask("ravi", "stats_assets", extra=more, category="cardio")
    assert "Bought, oldest first: Treadmill 1 on " in said and ", Treadmill 3 on " in said and "The purchase day of 4 is not recorded." in said
    in_db(run, gym, forget)
    assert "No purchase day is recorded for them." in ask("ravi", "stats_assets", extra=more, category="cardio")
    assert "The purchase day of 6 is not recorded." in ask("ravi", "stats_assets", extra=more)


SKILLS = {"report-fault", "keep-records", "look-up-cover", "count-and-compare", "find-guidance", "retire-a-thing"}


def test_each_skill_is_served_and_names_only_tools_that_exist(gym, run):
    from agentkit.mcp import server
    from saathi.app.wiring import MODULES
    registry = server.build(MODULES, {"general": "", "service": ""})
    tools = {t.name for t in run(registry.list_tools(run_middleware=False))}
    for name in SKILLS:
        text = run(registry.read_resource(f"skill://{name}/SKILL.md")).contents[0].content
        named = set(re.findall(r"\b(?:assets|complaints|cover|stats|guidance|retire)_[a-z]+\b", text))
        assert f"name: {name}\n" in text and named and named <= tools


def test_an_amc_and_a_warranty_are_counted_apart(ask):
    """"How many are not in AMC?" was answered with those that have neither."""
    more = {"stats_assets"}
    got = {only: int(ask("suresh", "stats_assets", extra=more, only=only).split()[0]) for only in
           ("covered", "under AMC", "under warranty", "without cover", "without AMC", "without warranty")}
    assert got["under AMC"] + got["without AMC"] == got["under warranty"] + got["without warranty"] == got["covered"] + got["without cover"] == 18
    assert (got["without cover"], got["without AMC"]) == (11, 16)
    assert "though some have a warranty" in ask("suresh", "stats_assets", extra=more, only="without AMC")
