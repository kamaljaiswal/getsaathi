"""One asset's page: its documents, what is missing, and the figures. Staff never get the bill or a cost."""
from datetime import date

from saathi.app import assets

from tests_panel import begin, browser, site  # noqa: F401


def test_age_and_share():
    assert assets._age(date(2025, 6, 27), date(2026, 12, 28)) == "1 year 6 months"
    assert assets._age(date(2026, 12, 20), date(2026, 12, 28)) == "Under a month"
    money = {"price": 100.0, "repairs": 25.0}
    assert assets._glance(None, date(2026, 12, 28), 2, money)[2] == {"k": "Paid for repairs", "amount": 25.0, "v": "25% of the price"}


def test_an_admin_sees_documents_and_gaps(site, run):  # noqa: F811
    async def work():
        async with browser() as b:
            await begin(b)
            line = next(a for a in (await b.get("/api/assets")).json()["assets"] if a["name"] == "Treadmill 3")
            page = (await b.get(f"/api/assets/{line['id']}")).json()
            assert page["documents"][0]["name"] == "Purchase bill"
            assert [f["k"] for f in page["glance"]] == ["Age", "Faults reported", "Paid for repairs"]
            assert ("purchase bill" in page["missing"]) == (page["documents"][0]["file"] is None)
            await b.post(f"/api/assets/{line['id']}/invoice", content=b"%PDF-1.4 made up")
            after = (await b.get(f"/api/assets/{line['id']}")).json()
            assert after["documents"][0]["file"] and "purchase bill" not in after["missing"]
    run(work())


def test_staff_get_no_bill_cost_or_gaps(site, run):  # noqa: F811
    from agentkit.storage import db
    from saathi.modules import people

    async def work():
        async with browser() as b:
            tenant = await begin(b)
            async with db.tx(tenant) as c:
                ravi = next(p for p in await people.everyone(c) if p.name == "Ravi")
                one = (await db.one(c, "select id from asset where name = 'Treadmill 3'"))["id"]
                page = await assets.one(c, ravi, one)
            assert "glance" not in page and "missing" not in page and "money" not in page
            assert all(d["name"] != "Purchase bill" for d in page["documents"])
    run(work())
