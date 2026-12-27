"""A bill is read by a workflow and offered to the admin. Nothing is saved by reading."""
import asyncio

import httpx
import pytest

from agentkit.sarvam import flow
from agentkit.sarvam.documents import Unreadable
from saathi.app import bills, costs

from tests_panel import begin, browser, site  # noqa: F401

READ = {"purchase_invoice_date": ["14/03/2026"], "purchase_invoice_dealer_name": ["METRO SUPPLIES"], "purchase_invoice_number": ["MS/1"],
        "purchase_invoice_total_amount": [48000], "purchase_invoice_serial_number": ["CA-1"],
        "purchase_invoice_items": [[{"model_no": "CoolAir 24"}]], "warranty_card_brand": []}


def test_a_bill_becomes_a_form():
    found, note = bills.suggest(READ)
    assert found == {"bought": "2026-03-14", "seller": "METRO SUPPLIES", "invoice": "MS/1", "price": "48000.00", "serial": "CA-1", "model": "CoolAir 24"}
    assert "check" in note


def test_a_bill_of_several_things_gives_no_price():
    found, note = bills.suggest(READ | {"purchase_invoice_items": [[{}, {}]]})
    assert "price" not in found and "serial" not in found and "2 items" in note


@pytest.mark.parametrize("data, says", [({"warranty_card_brand": ["X"]}, "warranty card"), ({"amc_contract_number": ["1"]}, "AMC"), ({}, "did not find")])
def test_another_paper_is_named(data, says):
    found, note = bills.suggest(data)
    assert found == {} and says in note


def test_another_paper_is_sent_where_it_belongs():
    card, report = (bills.suggest({f"{k}_brand": ["X"]})[1] for k in ("warranty_card", "service_report"))
    assert "Add warranty or AMC" in card and "warranty" not in report
    assert bills.STAYS in card and bills.STAYS in report


def answers(result):
    steps = iter([httpx.Response(409, headers={"Retry-After": "0"}), result])

    def handle(request):
        return httpx.Response(202, json={"flow_run_id": "r1"}) if request.method == "POST" else next(steps)
    return httpx.MockTransport(handle)


def test_the_workflow_is_waited_for(monkeypatch):
    monkeypatch.setenv("SARVAM_API_KEY", "a stand-in")

    async def work():
        got = await flow.read("f", "test", "a.pdf", b"%PDF-", "application/pdf", answers(httpx.Response(200, json={"data": READ})))
        assert got == READ
        with pytest.raises(Unreadable):
            await flow.read("f", "test", "a.pdf", b"%PDF-", "application/pdf", answers(httpx.Response(500)))
    asyncio.run(work())


def test_reading_fills_nothing_in_until_saved(site, run, monkeypatch):
    monkeypatch.setenv("SARVAM_FLOW_ID", "flw_stand_in")

    async def read(*a, **k):
        return READ
    monkeypatch.setattr(flow, "read", read)

    async def work():
        async with browser() as b:
            await begin(b)
            a = (await b.get("/api/assets")).json()["assets"][0]
            before = (await b.get(f"/api/assets/{a['id']}")).json()["money"]
            r = (await b.post(f"/api/assets/{a['id']}/invoice", content=b"%PDF-1.4 made up")).json()
            assert r["read"]["price"] == "48000.00"
            after = (await b.get(f"/api/assets/{a['id']}")).json()["money"]
            assert after["price"] == before["price"] and after["bill"]
            kept = await b.get(f"/api/files/{after['bill']}")
            assert kept.headers["content-type"] == "application/pdf"
            for _ in range(2):
                await b.post(f"/api/assets/{a['id']}/invoice", content=b"%PDF-1.4")
            assert (await b.post(f"/api/assets/{a['id']}/invoice", content=b"%PDF-1.4")).status_code == 429     # a made-up place: three a day
            assert (await b.post(f"/api/assets/{a['id']}/invoice", content=b"not a file")).status_code == 422
        monkeypatch.setattr(costs, "MADE_UP_READS", 0)                 # visitors have had the day's reading
        async with browser() as other:
            await begin(other)
            a = (await other.get("/api/assets")).json()["assets"][0]
            r = (await other.post(f"/api/assets/{a['id']}/invoice", content=b"%PDF-1.4")).json()
            assert r["read"] == {} and "Kept" in r["told"][0]
    run(work())
