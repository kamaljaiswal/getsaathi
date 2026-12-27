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


def test_a_lone_value_is_not_read_letter_by_letter():
    found, _ = bills.suggest(READ | {"purchase_invoice_total_amount": "48000", "purchase_invoice_number": "INV-7", "purchase_invoice_dealer_name": "METRO"})
    assert (found["price"], found["invoice"], found["seller"]) == ("48000.00", "INV-7", "METRO")


@pytest.mark.parametrize("data", [None, [], "nothing", {"purchase_invoice_number": None}])
def test_no_data_is_no_bill(data):
    found, note = bills.suggest(data)
    assert found == {} and "did not find" in note


@pytest.mark.parametrize("items", [["Treadmill X5"], [["Treadmill X5"]], "Treadmill X5", None, [[None]], [{"model_no": {"value": "X"}}], 7])
def test_odd_items_do_not_stop_the_upload(items):
    found, _ = bills.suggest(READ | {"purchase_invoice_items": items})
    assert found["price"] == "48000.00" and "model" not in found


def test_items_given_without_the_outer_list_are_still_counted():
    found, note = bills.suggest(READ | {"purchase_invoice_items": [{"model_no": "A"}, {"model_no": "B"}]})
    assert "price" not in found and "2 items" in note


def test_a_value_with_parts_inside_is_not_filled_in():
    found, _ = bills.suggest(READ | {"purchase_invoice_dealer_name": [{"value": "METRO"}], "purchase_invoice_total_amount": [True]})
    assert "seller" not in found and "price" not in found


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


def test_a_warranty_card_in_an_odd_shape():
    from saathi.modules import cover
    card = {"kind": "warranty", "company": "FitWorld", "months": 12}
    assert cover.meaning(card | {"not_covered": "water damage", "parts": 7}, 1)["exclusions"] == "water damage"
    assert cover.meaning(card | {"not_covered": [["x"], "belt"], "parts": {"part": "motor", "months": 24}}, 1)["periods"] == [["motor", 24]]
    assert cover.meaning(None, 1) is None


@pytest.mark.parametrize("said", ["14/03/2026", "14-03-2026", "14.03.2026", "2026-03-14", "14 March 2026", "14 Mar, 2026", "14-Mar-2026"])
def test_a_date_as_bills_write_it(said):
    assert bills.suggest({"purchase_invoice_number": ["7"], "purchase_invoice_date": [said]})[0]["bought"] == "2026-03-14"


@pytest.mark.parametrize("said", ["14/03/26", "03/14/2026", "31-02-2026", "last week"])
def test_a_date_we_cannot_be_sure_of_is_left_empty(said):
    assert not bills.suggest({"purchase_invoice_number": ["7"], "purchase_invoice_date": [said]})[0].get("bought")
