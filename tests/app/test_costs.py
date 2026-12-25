"""Total cost of ownership: purchase, warranty and AMC, repairs. For admins only."""
from agentkit.storage import db

from tests_panel import begin, browser, site  # noqa: F401


async def printer(b):
    lines = (await b.get("/api/assets")).json()["assets"]
    return next(a for a in lines if a["name"] == "Treadmill 3")


def test_the_total_adds_up_and_changes(site, run):
    async def work():
        async with browser() as b:
            t = await begin(b)
            a = await printer(b)
            assert a["total"] == 92000
            assert (await b.post(f"/api/assets/{a['id']}/purchase", json={"bought": "2026-01-05", "price": "90000.50", "seller": "A", "invoice": "B-1"})).status_code == 200
            money = (await b.get(f"/api/assets/{a['id']}")).json()["money"]
            [paper] = money["papers"][:1]
            assert (await b.post(f"/api/contracts/{paper['id']}/cost", json={"cost": "1500"})).status_code == 200
            async with db.tx(t) as c:
                await c.execute("update complaint set status = 'closed', closed_at = now(), amount = 700 where asset = %s", (a["id"],))
            money = (await b.get(f"/api/assets/{a['id']}")).json()["money"]
            assert (money["price"], money["cover"], money["repairs"], money["total"], money["invoice"]) == (90000.5, 1500, 700, 92200.5, "B-1")
            assert (await b.post(f"/api/assets/{a['id']}/purchase", json={"bought": "2030-01-01"})).status_code == 422
            assert (await b.post(f"/api/assets/{a['id']}/purchase", json={"price": "-1"})).status_code == 422
    run(work())


def test_staff_see_no_money_and_change_none(site, run):
    async def work():
        async with browser() as b:
            t = await begin(b)
            a = await printer(b)
            async with db.tx(t) as c:
                await c.execute("update person set role = 'staff', owner = false where name = 'Suresh'")
            page = (await b.get(f"/api/assets/{a['id']}")).json()
            assert "money" not in page and "spent" not in page and "total" not in await printer(b)
            assert (await b.post(f"/api/assets/{a['id']}/purchase", json={"price": "1"})).status_code == 403
            assert (await b.post("/api/contracts/1/cost", json={"cost": "1"})).status_code == 403
    run(work())


def test_one_place_cannot_change_anothers(site, run):
    async def work():
        async with browser() as b:
            await begin(b)
            async with db.tx(site) as c:
                other = (await db.one(c, "select id from asset limit 1"))["id"]
            assert (await b.post(f"/api/assets/{other}/purchase", json={"price": "1"})).status_code == 404
    run(work())
