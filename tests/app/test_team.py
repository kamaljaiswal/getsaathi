"""Changing people and vendors in the panel. No number here is real."""
from test_signin import FIRM, NOBODY, RAVI, SURESH, UNLISTED, browser, enter, phones  # noqa: F401
from tests_panel import begin, browser as visitor, site  # noqa: F401

from agentkit.storage import db
from saathi.modules import vendors


def person(rank="staff", number=None, name="Ravi Kumar", language="kn"):
    return {"name": name, "language": language, "rank": rank, "number": number}


def firm(number=None, messages=True, calls=False, name="FitWorld", language="hi"):
    return {"name": name, "language": language, "number": number, "messages": messages, "calls": calls}


def test_an_owner_changes_people_and_vendors(gym, run, phones):   # noqa: F811
    async def work():
        async with browser() as b:
            assert (await enter(b, phones)).status_code == 200
            page = (await b.get("/api/team")).json()
            suresh, ravi = page["people"][0], page["people"][1]
            fit = next(v for v in page["vendors"] if v["name"] == "FitWorld")
            assert page["numbers"] and suresh["may"] == {"edit": True, "rank": False, "number": False} and ravi["may"]["number"]

            to = f"/api/team/people/{ravi['id']}"
            assert (await b.post(to, json=person(number=UNLISTED))).status_code == 422
            assert (await b.post(to, json=person(number=SURESH))).status_code == 409
            assert (await b.post(to, json=person(number=FIRM))).status_code == 409
            assert (await b.post(to, json=person(name='Ravi "x"'))).status_code == 422
            assert (await b.post(to, json=person(language="xx"))).status_code == 422
            assert (await b.post(to, json=person("admin", NOBODY, language="hi"))).status_code == 200
            now = (await b.get("/api/team")).json()["people"][1]
            assert (now["name"], now["rank"], now["language"], now["reached"]) == ("Ravi Kumar", "admin", "hi", f"WhatsApp, ending {NOBODY[-4:]}")
            assert (await b.post(to, json=person("admin", ""))).status_code == 200
            assert (await b.get("/api/team")).json()["people"][1]["reached"] == "Not connected"

            mine = f"/api/team/people/{suresh['id']}"
            assert (await b.post(mine, json=person("owner", RAVI, "Suresh", "hi"))).status_code == 403      # not one's own number
            assert (await b.post(mine, json=person("staff", None, "Suresh", "hi"))).status_code == 403      # nor one's own role

            to = f"/api/team/vendors/{fit['id']}"
            assert (await b.post(to, json=firm(""))).status_code == 422                                      # agreed, with no number
            assert (await b.post(to, json=firm(SURESH))).status_code == 409
            assert (await b.post(to, json=firm(name="CoolCare"))).status_code == 409
            assert (await b.post(to, json=firm(RAVI))).status_code == 200                                    # free since Ravi left it
            got = next(v for v in (await b.get("/api/team")).json()["vendors"] if v["id"] == fit["id"])
            assert got["messages"] and not got["calls"] and got["reached"].endswith(RAVI[-4:])
            assert (await b.post("/api/team/vendors/999999", json=firm())).status_code == 404
            async with db.tx(gym) as c:
                assert (await vendors.get(c, fit["id"])).address == f"whatsapp:{RAVI}"
    run(work())


def test_staff_cannot_and_a_made_up_place_takes_no_number(site, run, monkeypatch):   # noqa: F811
    monkeypatch.setenv("WHATSAPP_ALLOWED", NOBODY)

    async def work():
        async with visitor() as b:
            t = await begin(b)
            page = (await b.get("/api/team")).json()
            ravi, fit = page["people"][1], page["vendors"][0]
            assert not page["numbers"]
            assert (await b.post(f"/api/team/people/{ravi['id']}", json=person(number=NOBODY))).status_code == 403
            assert (await b.post(f"/api/team/vendors/{fit['id']}", json=firm(NOBODY, name=fit["name"]))).status_code == 403
            assert (await b.post(f"/api/team/people/{ravi['id']}", json=person())).status_code == 200
            async with db.tx(t) as c:
                await c.execute("update person set role = 'staff', owner = false where name = 'Suresh'")
            assert (await b.post(f"/api/team/people/{ravi['id']}", json=person())).status_code == 403
    run(work())
