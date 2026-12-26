"""A thing leaves: told in the chat or begun in the panel. It goes off the list, and its record stays."""
import pytest
from test_checks import as_staff, at  # noqa: F401
from test_steps import talk
from tests_panel import site  # noqa: F401

from agentkit.storage import db
from saathi.modules import assets, cover

CHAT = [(r"sold the leg press for 5000", ("retire_thing", {"words": "leg press", "how": "sold", "amount": "5000"})), (r"sold", ("retire_thing", {"words": "leg press", "how": "sold"})),
        (r"remove", ("retire_thing", {"words": "hall ac"})), (r"stolen", ("retire_thing", {"words": "treadmill", "how": "stolen"})),
        (r"where is the bench", ("assets_card", {"words": "bench press"})), (r"where", ("assets_card", {"words": "leg press"})), (r"new leg press", ("assets_register", {"name": "leg press", "place": "strength area"})),
        (r"noisy", ("complaints_report", {"machine": "leg press", "problem": "noisy"}))]
ROUTES = [(r"sold|remove|stolen|new", "records"), (r"where", "general"), (r"noisy", "service")]


def chat(run, *says, who="suresh"):
    async def work():
        t = await talk(chat=CHAT)
        t.app.router.rules = ROUTES
        return [await t.say(s, who) for s in says]
    return run(work())


async def one(tenant, tag):
    async with db.tx(tenant) as c:
        return await db.one(c, "select id, retired_on, retired_how, retired_for from asset where tag = %s", tag)


def test_sold_with_the_price_in_one_message(gym, run):
    got = chat(run, "we sold the leg press for 5000", "yes", "where is the leg press?")
    assert got[0] == ["Leg press (strength area, tag LP1) was sold for Rs 5,000. I will take it off your list and keep its history. Shall I do that?"]
    assert "off your list" in got[1][0] and "it was sold" in got[2][0]
    row = run(one(gym, "LP1"))
    assert (row["retired_how"], row["retired_for"]) == ("sold", 5000) and row["retired_on"]


def test_it_asks_what_is_missing_and_no_changes_nothing(gym, run):
    got = chat(run, "we sold the leg press", "I don't know", "no", "remove the hall ac", "it was scrapped")
    assert got[0] == ["How much did you get for Leg press?"] and "was sold. I will" in got[1][0] and "not done anything" in got[2][0]
    assert got[3] == ["What happened to Hall AC: was it sold, scrapped, given away or lost?"]
    assert "was scrapped. Its AMC with CoolCare still runs until" in got[4][0]
    assert not run(one(gym, "LP1"))["retired_on"] and not run(one(gym, "AC1"))["retired_on"]


def test_an_unclear_name_is_asked_about(gym, run):
    got = chat(run, "a treadmill was stolen", "treadmill 2", "yes")
    assert got[0][0].startswith("Which one: Treadmill 1") and "was lost or stolen" in got[1][0]
    assert run(one(gym, "T2"))["retired_how"] == "lost"


def test_staff_have_no_such_tool(gym, run):
    chat(run, "we sold the leg press for 5000", "yes", who="ravi")
    assert not run(one(gym, "LP1"))["retired_on"]


def test_an_open_repair_comes_first(gym, run):
    got = chat(run, "leg press is noisy", "yes", "we sold the leg press for 5000")
    assert "still has an open repair: noisy" in " ".join(got[2]) and not run(one(gym, "LP1"))["retired_on"]


def test_its_tag_is_not_given_again_and_its_papers_are_let_go(gym, run):
    async def soon():
        async with db.tx(gym) as c:
            return [k.asset for k in await cover.ending(c, 30)], [line.data["contract"] for line in await cover.due(c)]
    assert all(run(soon()))
    got = chat(run, "remove the hall ac", "it was scrapped", "yes", "we sold the leg press for 5000", "yes", "new leg press")
    ending, due = run(soon())
    assert run(one(gym, "AC1"))["id"] not in ending and not due
    assert "Leg press 2" in got[5][0] and "tag LP2" in got[5][0] and "one more" not in got[5][0]


def test_its_neighbour_is_never_meant(gym, run):
    """The bench press is still here, and "press" fits it too."""
    got = chat(run, "we sold the leg press for 5000", "yes", "leg press is noisy", "where is the bench press?")
    assert "it was sold" in " ".join(got[2]) and "Bench press" not in " ".join(got[2])


def test_in_the_panel_and_back_again(at):  # noqa: F811
    async def work(b, t):
        ids = {a["tag"]: a["id"] for a in (await b.get("/api/assets")).json()["assets"]}
        q = (await b.post("/api/questions", json={"do": "retire", "asset": ids["LP1"]})).json()["question"]
        for given in ({"say": "words", "text": "sold it"}, {"say": "words", "text": "5000"}, {"say": "yes"}):
            got = (await b.post(f"/api/questions/{q['id']}", json={"version": q["version"], **given})).json()
            q = got["question"]
        assert "off your list" in got["told"][0]
        page = (await b.get("/api/assets")).json()
        assert "LP1" not in {a["tag"] for a in page["assets"]} and page["retired"][0]["how"] == "sold" and page["retired"][0]["amount"] == 5000
        one = (await b.get(f"/api/assets/{ids['LP1']}")).json()
        assert one["state"] == "Retired" and one["money"]["price"] == 96000 and (await b.get("/api/home")).status_code == 200
        assert (await b.post("/api/questions", json={"do": "retire", "asset": ids["LP1"]})).status_code == 404
        assert (await b.post(f"/api/assets/{ids['LP1']}/back", json={})).status_code == 200
        assert (await b.post(f"/api/assets/{ids['LP1']}/back", json={})).status_code == 409
        page = (await b.get("/api/assets")).json()
        assert "LP1" in {a["tag"] for a in page["assets"]} and not page["retired"]
    at(work)


def test_staff_may_not_and_see_no_price(at):  # noqa: F811
    async def work(b, t):
        ids = {a["tag"]: a["id"] for a in (await b.get("/api/assets")).json()["assets"]}
        await make_left(t, ids["LP1"])
        await as_staff(t)
        page = (await b.get("/api/assets")).json()
        assert page["retired"] and "amount" not in page["retired"][0]
        assert (await b.post("/api/questions", json={"do": "retire", "asset": ids["T1"]})).status_code == 403
        assert (await b.post(f"/api/assets/{ids['LP1']}/back", json={})).status_code == 403
    at(work)


def test_old_repairs_still_have_its_name(at):  # noqa: F811
    async def work(b, t):
        async with db.tx(t) as c:
            id = (await db.one(c, "select asset from complaint limit 1"))["asset"]
            await c.execute("update complaint set status = 'closed', closed_at = now()")
        await make_left(t, id)
        assert (await b.get("/api/repairs")).json()["closed"][0]["name"] == "Treadmill 3"
        assert (await b.get("/api/home")).status_code == 200 and (await b.get("/demo/state")).status_code == 200
    at(work)


async def make_left(t, id):
    async with db.tx(t) as c:
        who = await db.one(c, "select id, tenant, name, role from person where role = 'manager' limit 1")
        from agentkit.identity import Caller
        assert await assets.leave(c, Caller(who["tenant"], who["id"], who["name"], who["role"], ""), id, "sold", "5000")


@pytest.mark.parametrize("text, how", [("we sold it", "sold"), ("kabadi ko de diya", "scrapped"), ("donated to a school", "given"), ("chori ho gaya", "lost"),
                                       ("sold or scrapped", None), ("yes", None), ("was it sold?", None)])
def test_what_happened(text, how):
    from saathi.modules.retire.action import how_of
    assert how_of(text) == how
