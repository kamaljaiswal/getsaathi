"""Regular service: the dates, who may set them, and where they show."""
from datetime import date, datetime

import pytest
from fastapi import HTTPException

from agentkit.messages import Receipt
from agentkit.storage import db, outbox
from saathi.app import costs, morning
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
            id, page = await one(b, "Treadmill 2")
            assert page["service"] is None
            assert (await b.post(f"/api/assets/{id}/service/done", json={})).status_code == 409
            assert (await b.post(f"/api/assets/{id}/service", json={"every": 6})).status_code == 200
            _, page = await one(b, "Treadmill 2")
            assert page["service"]["due"] == upkeep.after(TODAY, 6).isoformat() and page["service"]["stands"] == "On time"
            for _ in range(2):                                       # twice on a day is once
                assert (await b.post(f"/api/assets/{id}/service/done", json={})).status_code == 200
            await b.post(f"/api/assets/{id}/service/done", json={"on": "2026-11-01"})     # written down late
            _, page = await one(b, "Treadmill 2")
            assert page["service"]["due"] == upkeep.after(TODAY, 6).isoformat()
            assert [e["what"] for e in page["life"]].count("Serviced") == 2
            await b.post(f"/api/assets/{id}/service", json={"every": None})
            _, page = await one(b, "Treadmill 2")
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


async def wake(gym, channel):
    await morning.every_place(datetime(2026, 12, 28, 9))
    while await outbox.send_one({"console": channel}, morning.lost):
        pass
    sent, channel.sent = channel.sent, []
    return sent


class Phone:
    """WhatsApp that refuses while `shut`, as Meta does after 24 hours of silence."""
    def __init__(self):
        self.sent, self.shut = [], False

    async def send(self, message, ref):
        self.sent.append(message)
        return Receipt("failed", error="131047") if self.shut else Receipt("accepted", f"id-{ref}")


async def mine(gym, sql="update contract set ends = ends + 1000"):
    async with db.tx(gym) as c:
        await c.execute(sql)


def test_the_admin_is_told_once_and_again_when_overdue(gym, run, monkeypatch):
    async def work():
        await mine(gym)                                  # no renewal question in the way
        phone = Phone()
        [m] = await wake(gym, phone)
        assert m.to == "console:suresh" and m.text.splitlines() == [
            "Regular service to arrange:", "- Exercise bike 1: overdue since 24 December", "- Treadmill 1: due on 7 January",
            "When it is done, mark it on its page in the admin panel."]
        assert await wake(gym, phone) == []
        monkeypatch.setattr(db, "_fixed_today", date(2027, 1, 8))
        [m] = await wake(gym, phone)
        assert "- Treadmill 1: overdue since 7 January" in m.text and "Exercise bike" not in m.text
    run(work())


def test_a_retired_one_is_not_told_of(gym, run):
    async def work():
        await mine(gym)
        await mine(gym, "update asset set retired_on = '2026-12-01', retired_how = 'sold' where tag in ('CB1', 'T1')")
        assert await wake(gym, Phone()) == []
    run(work())


def test_what_did_not_arrive_goes_when_they_write(gym, run):
    async def work():
        await mine(gym)
        phone = Phone()
        phone.shut = True
        assert len(await wake(gym, phone)) == 1
        assert await wake(gym, phone) == []              # not tried again and again
        async with db.tx(gym) as c:
            boss = (await people.managers(c))[0]
        [again] = await morning.while_here(boss)
        assert "Exercise bike 1" in again.text and "Treadmill 1" in again.text
        assert await morning.while_here(boss) == []
    run(work())


def test_an_overdue_date_may_stay_when_only_the_months_change(site, run):  # noqa: F811
    async def work():
        async with browser() as b:
            await begin(b)
            id, page = await one(b, "Exercise bike 1")
            due = page["service"]["due"]
            assert (await b.post(f"/api/assets/{id}/service", json={"every": 4, "due": due})).status_code == 200
            _, page = await one(b, "Exercise bike 1")
            assert (page["service"]["every"], page["service"]["due"], page["service"]["stands"]) == (4, due, "Overdue")
            assert (await b.post(f"/api/assets/{id}/service", json={"every": 4, "due": "2026-01-01"})).status_code == 422
    run(work())


def test_staff_may_not_set_it_and_another_place_is_not_seen(site, run):  # noqa: F811
    async def work():
        async with browser() as b:
            tenant = await begin(b)
            async with db.tx(tenant) as c:
                assert len(await upkeep.plans(c)) == 4
                ravi = next(p for p in await people.everyone(c) if p.name == "Ravi")
                assert await stats.life(c, ravi, next(iter(await upkeep.plans(c))))
            with pytest.raises(HTTPException) as no:
                costs.admin((ravi, None))
            assert no.value.status_code == 403
        async with db.tx(tenant + 999) as c:
            assert await upkeep.plans(c) == {}
    run(work())
