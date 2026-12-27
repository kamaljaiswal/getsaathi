"""Regular service: the dates, who may set them, and where they show."""
from datetime import date

import pytest
from fastapi import HTTPException

from agentkit.storage import db
from saathi.app import costs
from saathi.modules import people, stats, upkeep

from conftest import TODAY
from tests_panel import begin, browser, site  # noqa: F401


def test_the_next_day():
    assert upkeep.after(date(2026, 8, 31), 6) == date(2027, 2, 28)
    assert upkeep.after(date(2026, 12, 28), 1) == date(2027, 1, 28)
    assert [upkeep.stands(date(2026, 12, d), date(2026, 12, 28)) for d in (27, 28)] == ["Overdue", "Due soon"]
    assert upkeep.stands(date(2027, 3, 1), date(2026, 12, 28)) == "On time"


async def one(b, name):
    line = next(a for a in (await b.get("/api/assets")).json()["assets"] if a["name"] == name)
    return line["id"], (await b.get(f"/api/assets/{line['id']}")).json()


def test_set_done_and_stopped(site, run):  # noqa: F811
    async def work():
        async with browser() as b:
            await begin(b)
            id, page = await one(b, "Treadmill 3")
            assert page["service"] is None
            assert (await b.post(f"/api/assets/{id}/service/done", json={})).status_code == 409
            assert (await b.post(f"/api/assets/{id}/service", json={"every": 6})).status_code == 200
            _, page = await one(b, "Treadmill 3")
            assert page["service"]["due"] == upkeep.after(TODAY, 6).isoformat() and page["service"]["stands"] == "On time"
            for _ in range(2):                                       # twice on a day is once
                assert (await b.post(f"/api/assets/{id}/service/done", json={})).status_code == 200
            await b.post(f"/api/assets/{id}/service/done", json={"on": "2026-11-01"})     # written down late
            _, page = await one(b, "Treadmill 3")
            assert page["service"]["due"] == upkeep.after(TODAY, 6).isoformat()
            assert [e["what"] for e in page["life"]].count("Serviced") == 2
            await b.post(f"/api/assets/{id}/service", json={"every": None})
            _, page = await one(b, "Treadmill 3")
            assert page["service"] is None and "Serviced" in [e["what"] for e in page["life"]]
    run(work())


def test_refused_dates_and_numbers(site, run):  # noqa: F811
    async def work():
        async with browser() as b:
            await begin(b)
            id, _ = await one(b, "Treadmill 3")
            for bad in ({"every": 0}, {"every": 61}, {"every": 6, "due": "2026-01-01"}, {"every": 6, "due": "2050-01-01"}):
                assert (await b.post(f"/api/assets/{id}/service", json=bad)).status_code == 422, bad
            await b.post(f"/api/assets/{id}/service", json={"every": 6})
            assert (await b.post(f"/api/assets/{id}/service/done", json={"on": "2027-01-01"})).status_code == 422
            assert (await b.post("/api/assets/999999/service", json={"every": 6})).status_code == 404
    run(work())


def test_home_shows_what_is_due(site, run):  # noqa: F811
    async def work():
        async with browser() as b:
            await begin(b)
            coming = (await b.get("/api/home")).json()["coming"]
            assert coming[0]["title"] == "Exercise bike 1: service due" and coming[0]["when"].startswith("Overdue")
            assert any(x["title"] == "Treadmill 1: service due" for x in coming)
    run(work())


def test_staff_may_not_set_it_and_another_place_is_not_seen(site, run):  # noqa: F811
    async def work():
        async with browser() as b:
            tenant = await begin(b)
            async with db.tx(tenant) as c:
                assert len(await upkeep.plans(c)) == 3
                ravi = next(p for p in await people.everyone(c) if p.name == "Ravi")
                assert await stats.life(c, ravi, next(iter(await upkeep.plans(c))))
            with pytest.raises(HTTPException) as no:
                costs.admin((ravi, None))
            assert no.value.status_code == 403
        async with db.tx(tenant + 999) as c:
            assert await upkeep.plans(c) == {}
    run(work())
