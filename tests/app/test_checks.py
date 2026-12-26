"""An asset check in the panel: start, say what is there, put the record right, and take the result away."""
import csv
import io

import pytest
from tests_panel import begin, browser, make, site  # noqa: F401

from agentkit.storage import db
from saathi.modules import assets, complaints, people


@pytest.fixture
def at(site, run):  # noqa: F811
    """at(work): `work(b, tenant)` with a visitor's panel open as its manager."""
    def go(work):
        async def inside():
            async with browser() as b:
                await work(b, await begin(b))
        run(inside())
    return go


async def checks(b):
    return (await b.get("/api/checks")).json()


async def started(b, **scope):
    assert (await b.post("/api/checks", json=scope)).status_code == 200
    now = (await checks(b))["now"]
    return now, {x["tag"]: f"/api/checks/{now['id']}/lines/{x['asset']}" for x in now["lines"]}


async def as_staff(t):
    await make(t, "update person set role = 'staff', owner = false where name = 'Suresh'")


def test_from_start_to_a_corrected_record(at):
    async def work(b, t):
        now, line = await started(b, category="Cardio")
        assert now["scope"] == "Cardio" and now["total"] == now["counts"]["waiting"] == len(line) == 6
        assert (await b.post("/api/checks", json={})).status_code == 409                      # one at a time
        assert (await b.post(line["T1"], json={"found": "here"})).status_code == 200
        assert (await b.post(line["T2"], json={"found": "moved"})).status_code == 422         # where to?
        assert (await b.post(line["T2"], json={"found": "moved", "note": 'the "store"'})).status_code == 422
        assert (await b.post(line["T2"], json={"found": "moved", "note": " store  room "})).status_code == 200
        assert (await b.post(line["CB1"], json={"found": "missing"})).status_code == 200
        lines = {a["tag"]: a for a in (await b.get("/api/assets")).json()["assets"]}
        assert lines["T2"]["place"] == "in the middle" and lines["CB1"]["state"] == "Not found"      # said is not yet changed
        assert (await b.post(line["T1"] + "/settle", json={})).status_code == 409             # nothing is wrong with it
        assert "store room" in (await b.post(line["T2"] + "/settle", json={})).json()["told"][0]
        assert (await b.post(line["T2"], json={"found": "here"})).status_code == 409          # settled stays
        assert (await b.post(f"/api/checks/{now['id']}/end", json={})).status_code == 200
        assert (await b.post(line["CT1"], json={"found": "here"})).status_code == 409         # finished
        assert (await b.post(line["CB1"] + "/settle", json={})).status_code == 200            # it turned up later
        page = await checks(b)
        assert page["now"] is None and page["before"][0]["counts"] == {"here": 1, "moved": 1, "missing": 1, "waiting": 3}
        lines = {a["tag"]: a for a in (await b.get("/api/assets")).json()["assets"]}
        assert lines["T2"]["place"] == "store room" and lines["CB1"]["state"] == "Working"
        one = (await b.get(f"/api/assets/{lines['T2']['id']}")).json()
        assert one["checks"][0]["says"] == "Moved: store room" and one["checks"][0]["by"] == "Suresh"
        got = list(csv.DictReader(io.StringIO((await b.get(f"/api/checks/{now['id']}/csv")).content.decode("utf-8-sig"))))
        moved = next(r for r in got if r["Tag"] == "T2")                                      # the old place is still in the evidence
        assert (moved["Place on record"], moved["Result"], moved["Note"], moved["Put right"]) == ("in the middle", "Moved", "store room", "Record updated")
        assert next(r for r in got if r["Tag"] == "CT1")["Result"] == "Not checked"
    at(work)


def test_damaged_opens_the_usual_repair(at):
    async def work(b, t):
        _, line = await started(b, place="main hall")
        assert (await b.post(line["AC1"], json={"found": "damaged", "note": "not cooling"})).status_code == 200
        q = (await checks(b))["question"]
        assert "Hall AC" in q["text"] and "not cooling" in q["text"] and "CoolCare" in q["text"]
        async with db.tx(t) as c:
            hall = next(a.id for a in await assets.everything(c) if a.tag == "AC1")
            assert not await complaints.open_on(c, hall)                                      # nothing before the yes
        assert (await b.post(line["AC1"], json={"found": "damaged", "note": "still warm"})).status_code == 409      # one question at a time
        assert (await b.post(f"/api/questions/{q['id']}", json={"version": q["version"], "say": "yes"})).status_code == 200
        async with db.tx(t) as c:
            assert [x.problem for x in await complaints.open_on(c, hall)] == ["not cooling"]
    at(work)


def test_staff_say_what_they_find_and_no_more(at):
    async def work(b, t):
        now, line = await started(b)
        await as_staff(t)
        page = await checks(b)
        assert page["now"]["total"] == 18 and page["before"] == []
        assert (await b.post(line["T1"], json={"found": "moved", "note": "store room"})).status_code == 200
        for path in (line["T1"] + "/settle", f"/api/checks/{now['id']}/end", "/api/checks"):
            assert (await b.post(path, json={})).status_code == 403
        assert (await b.get(f"/api/checks/{now['id']}/csv")).status_code == 403
        assert (await b.post("/api/assets/1/about", json={"name": "Mine"})).status_code == 403
    at(work)


def test_an_admin_corrects_the_details(at):
    async def work(b, t):
        async with db.tx(t) as c:
            who = {p.name: p.id for p in await people.everyone(c)}
            t1 = next(a.id for a in await assets.everything(c) if a.tag == "T1")
        to, given = f"/api/assets/{t1}/about", {"name": "Treadmill A", "place": "upstairs", "category": "Running", "keeper": who["Suresh"]}
        assert (await b.post(to, json=given)).status_code == 200
        one = (await b.get(f"/api/assets/{t1}")).json()
        assert (one["name"], one["place"], one["category"], one["keeper"], one["tag"]) == ("Treadmill A", "upstairs", "Running", "Suresh", "T1")
        assert (await b.post(to, json=given | {"name": ""})).status_code == 422
        assert (await b.post(to, json=given | {"keeper": 999999})).status_code == 422
        assert (await b.post("/api/assets/999999/about", json=given)).status_code == 404
    at(work)


def test_another_place_sees_nothing_of_it(at, gym):
    async def work(b, t):
        now, line = await started(b)
        async with db.tx(gym) as c:                                                           # the gym that is not the visitor's
            assert await db.rows(c, "select * from asset_check") == [] == await db.rows(c, "select * from check_line")
        await make(t, "update check_line set name = '=1+1' where tag = 'T1'")
        got = (await b.get(f"/api/checks/{now['id']}/csv")).text
        assert "'=1+1" in got                                                                 # text, never a formula
        assert (await b.get("/api/checks/999999/csv")).status_code == 404
    at(work)
