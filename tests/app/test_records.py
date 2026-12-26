"""New things, warranties and AMCs, told in a chat: the real graph, tools and tables, and a scripted model."""
import pytest
from test_steps import talk

from agentkit.storage import db
from saathi.app import phrases

ROUTES = [(r"^no,|^actually", "correction"), (r"till|colour", "details"), (r"new|generator|bench|amc|warranty|cycle", "records"), (r"broken", "service")]
CHAT = [(r"generator.*powerco", ("cover_record", {"thing": "generator", "kind": "warranty", "vendor": "PowerCo", "until": "2 years"})),
        (r"new generator behind", ("assets_register", {"name": "generator", "place": "behind the desk"})),
        (r"new generator", ("assets_register", {"name": "generator"})), (r"new treadmill", ("assets_register", {"name": "treadmill", "place": "by the stairs"})),
        (r"something new", ("assets_register", {})),
        (r"actually.*bench", ("assets_register", {"name": "bench"})),
        (r"purifier.*only labour", ("cover_record", {"thing": "water purifier", "kind": "amc", "vendor": "CoolCare", "until": "31 March 2027", "left_out": "only labour is covered"})),
        (r"purifier.*coolcare.*filter", ("cover_record", {"thing": "water purifier", "kind": "amc", "vendor": "Cool Care", "until": "31 March 2027", "left_out": "filter"})),
        (r"renewed", ("cover_record", {"thing": "hall ac", "kind": "amc", "until": "1 year"})),
        (r"till 30 june", ("cover_record", {"until": "30 June 2027"})), (r"amc", ("cover_record", {"kind": "amc"}))]


async def rows(tenant, sql):
    async with db.tx(tenant) as c:
        return await db.rows(c, sql)


def chat(gym, run, *says, who="suresh"):
    """Each message with what came back, and the last answer of the managers."""
    async def work():
        t = await talk(chat=CHAT)
        t.app.router.rules = ROUTES
        return t, [await t.say(s, who) for s in says]
    return run(work())


def test_a_new_thing_is_asked_about_shown_and_saved(gym, run):
    _, got = chat(gym, run, "we have something new", "generator", "I don't know", "behind the desk", "yes")
    assert got[0] == ["You are adding a new asset. What is it called?"] and got[1] == ["Where is Generator kept?"]
    assert "Where is Generator kept?" in got[2][-1]
    assert got[3] == ["New: Generator behind the desk, with the tag G1. Shall I add it?"]
    assert got[4] == ["Added: Generator. Its tag is G1. Does it have a warranty or an AMC? Tell me with whom, and until when."]
    [a] = run(rows(gym, "select name, tag, place from asset where tag = 'G1'"))
    assert a == {"name": "Generator", "tag": "G1", "place": "behind the desk"}


def test_nothing_is_saved_without_a_yes(gym, run):
    _, got = chat(gym, run, "new generator behind the desk", "no")
    assert "not done anything" in got[1][0] and not run(rows(gym, "select 1 as x from asset where name = 'Generator'"))


def test_one_more_of_a_kind_gets_the_next_number_and_tag(gym, run):
    _, got = chat(gym, run, "new treadmill", "yes")
    assert got[0] == ["New: Treadmill 4 by the stairs, with the tag T4. Shall I add it?"]
    assert "Added: Treadmill 4" in got[1][0]


def test_a_correction_keeps_what_was_right(gym, run):
    _, got = chat(gym, run, "new generator behind the desk", "actually it is a bench")
    assert got[1][-1] == "New: Bench behind the desk, with the tag B1. Shall I add it?"


def test_an_amc_with_a_vendor_we_know(gym, run):
    _, got = chat(gym, run, "water purifier amc with coolcare, not the filter", "actually till 30 june", "yes")
    assert got[0] == ["Water purifier: AMC with CoolCare, until 31 March 2027. It covers everything except filter. Shall I save it?"]
    assert "until 30 June 2027" in got[1][-1]
    assert got[2] == ["Saved: Water purifier has CoolCare's AMC until 30 June 2027."]
    [k] = run(rows(gym, "select k.kind, k.parts, k.covers_rest from contract k join asset a on a.id = k.asset where a.tag = 'W1'"))
    assert k == {"kind": "amc", "parts": {"filter": False}, "covers_rest": True}
    assert len(run(rows(gym, "select 1 as x from vendor where name ilike 'cool%'"))) == 1


def test_unclear_cover_is_asked_about_and_may_stay_unknown(gym, run):
    _, got = chat(gym, run, "water purifier amc, only labour", "I don't know", "yes")
    assert got[0] == ["Is any part left out of the AMC?"] and "What it covers is not known." in got[1][0] and "Saved" in got[2][0]
    [k] = run(rows(gym, "select k.covers_rest from contract k join asset a on a.id = k.asset where a.tag = 'W1'"))
    assert k["covers_rest"] is None


def test_each_missing_thing_is_asked_one_at_a_time(gym, run):
    _, got = chat(gym, run, "add an amc", "water purifier", "with PureServ", "1 year", "no", "yes")
    assert [g[-1] for g in got[:4]] == ["For which one is this warranty or AMC?", "With whom is the AMC for Water purifier?",
                                       "Until when is the AMC? A date, or how long, such as 1 year.", "Is any part left out of the AMC?"]
    assert "It covers everything. PureServ is new here, so I will add the name. Shall I save it?" in got[4][0]
    assert "I cannot write to PureServ yet, so please call them when it breaks." in got[5][0]
    [v] = run(rows(gym, "select address, messages_ok_at from vendor where name = 'PureServ'"))
    assert v == {"address": None, "messages_ok_at": None}


def test_a_warranty_for_a_thing_we_do_not_have_adds_the_thing_first(gym, run):
    _, got = chat(gym, run, "generator has 2 years with powerco", "behind the desk", "yes", "no", "yes")
    assert got[0][-1] == "I do not have Generator on record yet, so I will add it first. Where is it kept?"
    assert "Added: Generator" in got[2][0] and got[2][-1] == "Is any part left out of the warranty?"
    assert "Generator: warranty with PowerCo" in got[3][0] and "Saved: Generator has PowerCo's warranty" in got[4][0]


def test_staff_ask_and_a_manager_approves(gym, run):
    async def work():
        t = await talk(chat=CHAT)
        t.app.router.rules = ROUTES
        first = await t.say("new generator behind the desk", "ravi")
        assert "Shall I ask Suresh to add it?" in first[-1]
        await t.say("yes", "ravi")
        assert not await rows(gym, "select 1 as x from asset where name = 'Generator'")
        assert t.sent[-1].to == "console:suresh" and "Ravi asks me to add Generator behind the desk" in t.sent[-1].text
        await t.say("yes", "suresh")
        assert any(m.to == "console:ravi" and "Suresh approved it" in m.text for m in t.sent)
        assert await rows(gym, "select 1 as x from asset where name = 'Generator'")
    run(work())


def test_staff_hear_when_a_manager_says_no(gym, run):
    async def work():
        t = await talk(chat=CHAT)
        t.app.router.rules = ROUTES
        await t.say("new generator behind the desk", "ravi")
        await t.say("yes", "ravi")
        await t.say("no", "suresh")
        assert any(m.to == "console:ravi" and "Suresh did not approve" in m.text for m in t.sent)
        assert not await rows(gym, "select 1 as x from asset where name = 'Generator'")
    run(work())


def test_another_language_goes_to_the_agent_so_that_records_stay_in_english(gym, run):
    async def work():
        t = await talk(chat=[(r"hattira", ("assets_register", {"place": "near the door"})), *CHAT])
        t.app.router.rules = [("hattira", "details"), *ROUTES]
        await t.say("new generator", "ravi")
        got = await t.say("bagilu hattira ide", "ravi")
        assert got[-1].startswith("New: Generator near the door")
        await t.say("haudu", "ravi")
        await t.say("haan add karo", "suresh")
        assert await rows(gym, "select 1 as x from asset where place = 'near the door' and name = 'Generator'")
    run(work())


def test_a_renewal_goes_on_with_the_same_vendor_from_the_day_after(gym, run):
    [old] = run(rows(gym, "select k.ends from contract k join asset a on a.id = k.asset where a.tag = 'AC1'"))
    _, got = chat(gym, run, "hall ac amc renewed for 1 year", "CoolCare", "no", "yes")
    assert got[0] == ["Is any part left out of the AMC?"] and "except" not in str(got)
    assert "Hall AC: AMC with CoolCare, from " in got[2][0] and "It follows the one that ends on" in got[2][0]
    [_, new] = run(rows(gym, "select k.starts, k.ends from contract k join asset a on a.id = k.asset where a.tag = 'AC1' order by k.ends"))
    assert (new["starts"] - old["ends"]).days == 1


def test_same_as_before_is_no_company(gym, run):
    _, got = chat(gym, run, "add an amc", "water purifier", "same as before")
    assert got[2][-1] == "With whom is the AMC for Water purifier?"


PAPER = {"thing": "bench press", "kind": "warranty", "vendor": "FitWorld", "until": "2 years", "since": "from today"}


@pytest.mark.parametrize("second, papers", [
    ({}, 1), ({"thing": ""}, 1), ({"since": "", "until": "2 years from today"}, 1), ({"vendor": "Fit World", "kind": "guarantee"}, 1), ({"until": "", "since": ""}, 1),
    ({"kind": "amc"}, 2), ({"vendor": "CoolCare"}, 2), ({"until": "5 years"}, 2), ({"thing": "squat rack"}, 2)])
def test_one_paper_told_twice_in_a_message_is_asked_about_once(gym, run, second, papers):
    """Seen with the real model: after "Saved" the same question came again."""
    async def work():
        t = await talk(chat=[(r"two years", [("cover_record", PAPER), ("cover_record", PAPER | second)])])
        t.app.router.rules = [(r"years", "records")]
        assert await t.say("the bench press has a warranty for two years", "suresh") == [phrases.MORE] * (papers - 1) + ["Is any part left out of the warranty?"]
        await t.say("nothing", "suresh")
        got = await t.say("yes", "suresh")
        assert "Saved: Bench press" in got[0] and len(got) == papers
    run(work())
