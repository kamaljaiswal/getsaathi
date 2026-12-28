"""Each real tool, called alone through the server, against the sample gym."""
import json
from dataclasses import replace

import pytest

from agentkit import drafts
from agentkit.identity import Caller, Manner, current_caller
from agentkit.mcp import server
from agentkit.storage import db

TOOLS = frozenset({"assets_card", "cover_check", "cover_due", "complaints_mine", "complaints_report"})


@pytest.fixture
def ask(gym, run):
    """ask(who, tool, **inputs) -> what the model reads."""
    from saathi.app.wiring import MODULES
    from saathi.modules import people
    drafts.register(MODULES)
    registry = server.build(MODULES, {"general": "", "service": ""})

    def go(who, tool, said="", extra=(), manner=Manner(), **inputs):
        async def inside():
            me = replace(await people.at(f"console:{who}"), tools=TOOLS | set(extra), said=said, turn="t1", manner=manner)
            token = current_caller.set(me)
            try:
                return (await registry.call_tool(tool, inputs)).content[0].text
            finally:
                current_caller.reset(token)
        return run(inside())
    return go


def in_db(run, tenant, work):
    async def inside():
        async with db.tx(tenant) as c:
            return await work(c)
    return run(inside())


def person(gym, run, who) -> Caller:
    from saathi.modules import people
    return run(people.at(f"console:{who}"))


def test_no_real_tool_shows_the_caller_and_each_names_its_roles(gym, run):
    from saathi.app.wiring import MODULES
    tools = run(server.build(MODULES, {"general": "", "service": ""}).list_tools(run_middleware=False))
    assert {t.name for t in tools} == TOOLS | {"desk_pass_on", "complaints_cost", "assets_list", "guidance_search", "complaints_fix", "complaints_ask", "assets_register", "cover_record", "cover_renew", "cover_vendors", "complaints_cancel", "retire_thing", "stats_assets", "stats_repairs", "stats_life", "upkeep_due"}
    for t in tools:
        assert "me" not in t.parameters["properties"] and t.meta["roles"] and t.description


def test_the_skill_is_served(gym, run):
    from saathi.app.wiring import MODULES
    skill = run(server.build(MODULES, {"general": "", "service": ""}).read_resource("skill://report-fault/SKILL.md"))
    assert "complaints_report" in skill.contents[0].content


def test_card(ask):
    assert ask("ravi", "assets_card", words="T3") == "Treadmill 3, ID T3. Place: near the door. Kind: Cardio. Kept by: Ravi. Model: RunWell R9. Serial number: SAMPLE-T2001."
    several = ask("ravi", "assets_card", words="treadmill")
    assert "Treadmill 1" in several and "Treadmill 3" in several
    assert ask("ravi", "assets_card", words="helicopter") == "I found no machine called helicopter."
    assert ask("ravi", "assets_card", words=" ") == "No machine was named."


def test_check(ask):
    covered = ask("ravi", "cover_check", words="T3")
    assert "Treadmill 3" in covered and "FitWorld" in covered and "warranty" in covered and "30 June 2027" in covered
    assert ask("ravi", "cover_check", words="T3", part="belt") != covered
    assert "CoolCare" in ask("ravi", "cover_check", words="hall ac")
    assert "Water purifier" in ask("ravi", "cover_check", words="water purifier")
    assert "Treadmill 2" in ask("ravi", "cover_check", words="treadmill")
    assert ask("ravi", "cover_check", words="helicopter") == "I found no machine called helicopter."


@pytest.mark.parametrize("tool, inputs, told", [
    ("assets_card", {"words": "helicopter"}, "I found no device called helicopter."), ("assets_card", {"words": " "}, "No device was named."),
    ("cover_check", {"words": "helicopter"}, "I found no device called helicopter."), ("cover_check", {"words": " "}, "No device was named."),
    ("cover_renew", {"words": " "}, "Which device is it for?"), ("complaints_cost", {"machine": "helicopter"}, "I found no device called helicopter.")])
def test_a_tool_uses_the_word_of_the_place(ask, tool, inputs, told):
    assert ask("suresh", tool, extra={tool}, manner=Manner("device"), **inputs) == told
    assert ask("suresh", tool, extra={tool}, **inputs) == told.replace("device", "machine")


def test_the_days_left_are_counted_for_the_model(ask):
    assert ask("ravi", "cover_check", words="hall ac").endswith(" Days left on it: 7.")
    assert ask("ravi", "cover_check", words="T3", part="belt").count("Days left on it:") == 1


def test_due(ask):
    assert ask("ravi", "cover_due") == "Hall AC: CoolCare's AMC ends on 4 January 2027. Days left on it: 7."
    assert "Treadmill 3: FitWorld's warranty ends on 30 June 2027." in ask("ravi", "cover_due", days=365)
    firms = ask("ravi", "cover_vendors", extra={"cover_vendors"})
    assert "CoolCare: covers Hall AC (AMC until 4 January 2027)" in firms and "Gets messages from Saathi." in firms and "FitWorld: covers " in firms
    assert ask("ravi", "cover_due", days=2) == "No warranty or AMC ends in the next 2 days."


def test_report_starts_a_draft_and_saves_nothing(ask, gym, run):
    said = "T3 belt tut gaya"
    assert ask("ravi", "complaints_report", said=said, machine="T3", problem="belt is broken", part="belt") == server.DONE
    ravi = person(gym, run, "ravi")
    draft = in_db(run, gym, lambda c: drafts.current(c, ravi))
    assert draft.action == "complaints.report" and draft.turn == "t1"
    assert draft.data["part"] == "belt" and draft.data["said"] == said
    assert not in_db(run, gym, lambda c: db.rows(c, "select * from complaint"))


def test_report_with_nothing_said_is_still_a_draft(ask, gym, run):
    assert json.loads(ask("ravi", "complaints_report")) == {"ended": True}
    ravi = person(gym, run, "ravi")
    draft = in_db(run, gym, lambda c: drafts.current(c, ravi))
    assert draft.asks and draft.summary is None


def test_mine_shows_staff_their_own_and_no_amounts(ask, gym, run):
    ravi, suresh = person(gym, run, "ravi").id, person(gym, run, "suresh").id

    async def fill(c):
        async def add(tag, problem, by, also, status="open", amount=None, day=None):
            await c.execute("insert into complaint (tenant, asset, problem, raised_by, also, status, amount, visit_day)"
                            " select tenant, id, %s, %s, %s, %s, %s, %s from asset where tag = %s",
                            (problem, by, also, status, amount, day, tag))
        await add("T1", "noisy", ravi, [], "fixed", 1500)
        await add("T2", "shaking", suresh, [ravi], "visit", None, "2026-12-30")
        await add("W1", "leaking", suresh, [])
        await c.execute("update complaint set created_at = '2026-12-26T20:00Z'")    # already the 27th in India
    assert ask("ravi", "complaints_mine") == "There are no fault reports to show."
    in_db(run, gym, fill)
    staff, manager = ask("ravi", "complaints_mine"), ask("suresh", "complaints_mine")
    assert "Treadmill 1: noisy" in staff and "Treadmill 2: shaking" in staff and "comes on 30 December 2026" in staff
    assert "Reported 27 December 2026" in staff
    assert "leaking" not in staff and "1,500" not in staff and "Cost" not in staff
    assert "leaking" in manager and "noisy" in manager and "Rs 1,500." in manager


def test_an_old_report_that_is_open_is_never_left_out(ask, gym, run):
    suresh = person(gym, run, "suresh").id

    async def fill(c, problem, status, many):
        await c.execute("insert into complaint (tenant, asset, problem, raised_by, status, closed_at) select a.tenant, a.id, %s || ' ' || n, %s, %s, case when %s = 'closed' then now() end"
                        " from asset a, generate_series(1, %s) n where a.tag = 'T1' order by n", (problem, suresh, status, status, many))
    in_db(run, gym, lambda c: fill(c, "old fault", "open", 1))
    in_db(run, gym, lambda c: fill(c, "mended", "closed", 12))
    lines = ask("suresh", "complaints_mine").splitlines()
    assert len(lines) == 11 and "old fault 1" in lines[-1] and "mended 12" in lines[0]      # the last ten, and the open one
    in_db(run, gym, lambda c: fill(c, "new fault", "open", 35))
    lines = ask("suresh", "complaints_mine").splitlines()
    assert len(lines) == 31 and lines[-1] == "6 older open reports are not listed here. The Repairs page shows them."


def test_another_tenant_sees_nothing(ask, gym, run):
    """The tools open the caller's own tenant, whatever the words say."""
    from saathi.app.wiring import MODULES
    stranger = Caller(gym + 1, 1, "Eve", "manager", "console:eve", tools=TOOLS)

    async def inside():
        token = current_caller.set(stranger)
        try:
            return (await server.build(MODULES, {"general": "", "service": ""}).call_tool("assets_card", {"words": "T3"})).content[0].text
        finally:
            current_caller.reset(token)
    assert run(inside()) == "I found no machine called T3."


def test_a_message_about_two_things_keeps_each_to_its_own_words():
    from saathi.modules.assets import find
    from saathi.modules.assets.queries import Asset
    from dataclasses import fields
    make = lambda i, tag, name, place: Asset(**{f.name: {"id": i, "tag": tag, "name": name, "place": place, "also_called": []}.get(f.name) for f in fields(Asset)})
    things = [make(1, "T1", "Treadmill 1", "by the window"), make(3, "T3", "Treadmill 3", "near the door"), make(4, "AC1", "Hall AC", "main hall")]
    said = "when does the hall AC AMC end? also the treadmill near the door is making noise"
    assert [a.tag for a in find("the treadmill near the door", things, said)] == ["T3"]
    assert [a.tag for a in find("hall ac", things, said)] == ["AC1"]
