"""The weekly report: counted by our code, written by an agent (here a stand-in), checked before anybody sees it."""
import importlib.util
import io
import json
from datetime import datetime, timedelta
from pathlib import Path

import httpx
import pytest
from PIL import Image
from tests_panel import begin, browser, make, site  # noqa: F401

from agentkit import photos
from agentkit.storage import db
from saathi.app import reporter, reports as page, web
from saathi.modules import people, reports

AGENT = Path(reports.__file__).parent / "agent"
spec = importlib.util.spec_from_file_location("make_report", AGENT / "make_report.py")
template = importlib.util.module_from_spec(spec)
spec.loader.exec_module(template)
WORDS = {"headline": "One repair is open.", "summary": "FitWorld was told.", "needs": []}


def pdf_of(text: str) -> bytes:
    """The smallest PDF that says this."""
    lines = " ".join(f"({x}) Tj T*" for x in (text[i:i + 90].replace("(", r"\(").replace(")", r"\)") for i in range(0, len(text), 90)))
    draw = f"BT /F1 8 Tf 10 TL 20 800 Td {lines} ET".encode()
    parts = [b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Kids[3 0 R]/Count 1>>", b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>",
             b"<</Length %d>>stream\n%s\nendstream" % (len(draw), draw), b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>"]
    out, at = b"%PDF-1.4\n", []
    for i, p in enumerate(parts, 1):
        at.append(len(out))
        out += b"%d 0 obj%s endobj\n" % (i, p)
    x = len(out)
    return out + b"xref\n0 6\n%010d %d f \n" % (0, 65535) + b"".join(b"%010d 00000 n \n" % n for n in at) + b"trailer<</Size 6/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF" % x


def said(f: dict, extra: str = "") -> bytes:
    return pdf_of(" ".join(str(x) for x in reports.rules._texts(f)) + " " + extra)


class Stand:
    """In place of the agent at Sarvam."""
    def __init__(self, *extras, state="completed"):
        self.extras, self._state, self.forgotten, self.sent = list(extras), state, [], []

    async def open(self):
        return f"s{len(self.sent)}"

    async def start(self, session, say, files):
        self.sent.append(files)
        return "t"

    async def state(self, session, turn):
        return self._state

    async def made(self, session, name):
        extra = self.extras.pop(0)
        return None if extra is None else said(self.sent[-1]["figures.json"], extra)

    async def forget(self, session):
        self.forgotten.append(session)


@pytest.fixture
def at(site, run, monkeypatch):  # noqa: F811
    """at(work, agent): `work(b, tenant)` with a visitor's panel open as its manager."""
    def go(work, stand=None):
        monkeypatch.setenv("SARVAM_REPORT_AGENT_ID", "a stand-in")
        monkeypatch.setattr(reporter, "agent", lambda: stand)
        page._made.clear()

        async def inside():
            async with browser() as b:
                await work(b, await begin(b))
        run(inside())
    return go


async def newest(b):
    return (await b.get("/api/reports")).json()["reports"][0]


def test_asked_for_made_checked_and_taken_along(at):
    stand = Stand("")

    async def work(b, t):
        assert (await b.post("/api/reports", json={})).status_code == 200
        assert (await b.post("/api/reports", json={})).status_code == 409                     # one at a time
        r = await newest(b)
        assert r["state"] == "making" and r["by"] == "Suresh" and r["totals"]["still_open"] == 1
        assert (await b.get(f"/api/reports/{r['id']}/pdf")).status_code == 404                # nothing to see yet
        await reporter.step()
        await reporter.step()
        assert (await newest(b))["state"] == "ready" and stand.forgotten == ["s0"]            # nothing stays at Sarvam
        got = await b.get(f"/api/reports/{r['id']}/pdf")
        assert got.content.startswith(b"%PDF-") and got.headers["content-disposition"].startswith("inline") and "no-store" in got.headers["cache-control"]
        assert (await b.get(f"/api/reports/{r['id']}/pdf?download=true")).headers["content-disposition"].startswith("attachment")
        sent = json.dumps(stand.sent[0])
        assert "FitWorld" in sent and "Ravi" not in sent and "web:" not in sent               # no staff, no addresses
        async with browser("10.0.0.10") as other:                                             # another copy never sees it
            assert (await other.get(f"/api/reports/{r['id']}/pdf")).status_code == 401
            await other.post("/demo/start", json={"place": "gym"})
            await other.post("/demo/panel")
            assert (await other.get(f"/api/reports/{r['id']}/pdf")).status_code == 404 and (await other.get("/api/reports")).json()["reports"] == []
        await make(t, "update person set role = 'staff', owner = false where name = 'Suresh'")
        for answer in (await b.get("/api/reports"), await b.get(f"/api/reports/{r['id']}/pdf"), await b.post("/api/reports", json={})):
            assert answer.status_code == 403
    at(work, stand)


def test_a_wrong_one_is_never_shown_and_made_again(at):
    async def work(b, t):
        await b.post("/api/reports", json={})
        for _ in range(2):
            await reporter.step()
        r = await newest(b)
        assert r["state"] == "making" and (await b.get(f"/api/reports/{r['id']}/pdf")).status_code == 404
        for _ in range(4):
            await reporter.step()
        assert (await newest(b))["state"] == "ready" and (await newest(b))["again"]
    at(work, Stand("We spent 98765 on it", None, ""))

    async def never(b, t):
        await b.post("/api/reports", json={})
        for _ in range(9):
            await reporter.step()
        assert (await newest(b))["state"] == "failed"
        assert (await b.post("/api/reports", json={})).status_code == 200                     # they may ask again
    at(never, Stand("safe to use", "seven are open", "98765"))


def test_a_silent_agent_and_a_lost_connection_do_not_keep_it_for_ever(at, monkeypatch):
    async def work(b, t):
        await b.post("/api/reports", json={})
        await reporter.step()
        await reporter.step()
        assert (await newest(b))["state"] == "making"                                         # it still works on it
        for _ in range(3):
            await make(t, "update report set since = now() - interval '3 minutes' where state = 'making'")
            await reporter.step()
            await reporter.step()
        assert (await newest(b))["state"] == "failed"
    at(work, Stand(state="in_progress"))

    class Gone(Stand):
        async def open(self):
            raise httpx.ConnectError("no")

    async def gone(b, t):
        await b.post("/api/reports", json={})
        for _ in range(3):
            await reporter.step()
            await reporter.step()                                                             # too soon to try again
            await make(t, "update report set since = now() - interval '1 minute' where state = 'making'")
            await reporter.step()
        assert (await newest(b))["state"] == "failed"
    at(gone, Gone())


def test_limits_and_the_simulation(at, monkeypatch):
    async def work(b, t):
        monkeypatch.setattr(db, "_fixed_today", None)          # the repair above is stamped by the real clock, so count by it too
        assert (await b.get("/demo/report")).json() == {"on": True, "report": None}
        for n in range(3):
            assert (await b.post("/demo/report", json={})).status_code == 200
            await reporter.step()
            await reporter.step()
            r = (await b.get("/demo/report")).json()["report"]
            assert r["state"] == "ready" and r["totals"]["reported"] == 1 and (await b.get(f"/demo/report/{r['id']}/pdf")).content.startswith(b"%PDF-")
        assert (await b.post("/demo/report", json={})).status_code == 429
        assert (await httpx.AsyncClient(transport=b._transport, base_url="http://localhost").post("/demo/report", json={})).status_code == 403
        monkeypatch.setenv("SARVAM_REPORT_AGENT_ID", "")
        assert (await b.post("/api/reports", json={})).status_code == 503 and not (await b.get("/api/reports")).json()["on"]
    at(work, Stand("", "", ""))


def test_the_brand_kit(at):
    async def work(b, t):
        look = (await b.get("/api/reports")).json()["look"]
        assert look["name"] == "Pragati Gym" and look["colour"] == "#c2410c" and look["logo"].startswith("data:image/svg+xml") and not look["own_logo"]
        new = {"name": "Pragati Fitness", "line": "Indiranagar, Bengaluru", "colour": "#1D4ED8", "weekly": True}
        assert (await b.post("/api/reports/look", json=new | {"colour": "#ffee99"})).status_code == 422     # not to be read on white
        assert (await b.post("/api/reports/look", json=new | {"colour": "red;}"})).status_code == 422
        assert (await b.post("/api/reports/look", json=new | {"name": "<b>"})).status_code == 422
        assert (await b.post("/api/reports/look", json=new)).status_code == 200
        out = io.BytesIO()
        Image.new("RGBA", (900, 300), (10, 20, 30, 0)).save(out, "PNG")
        assert (await b.post("/api/reports/logo", content=b"<svg onload=alert(1)>")).status_code == 422
        assert (await b.post("/api/reports/logo", content=out.getvalue())).status_code == 200
        look = (await b.get("/api/reports")).json()["look"]
        assert look["name"] == "Pragati Fitness" and look["colour"] == "#1d4ed8" and look["weekly"] and look["own_logo"] and look["logo"].startswith("data:image/png")
        assert (await b.get("/api/me")).json()["place"] == "Pragati Gym"                      # only the reports wear it
        assert (await b.post("/api/reports/logo/remove", json={})).status_code == 200
        assert (await b.get("/api/reports")).json()["look"]["logo"].startswith("data:image/svg+xml")
    at(work)


def test_a_logo_stays_see_through_and_small():
    out = io.BytesIO()
    Image.new("RGBA", (1200, 600), (0, 0, 0, 0)).save(out, "PNG")
    small = Image.open(io.BytesIO(photos.logo(out.getvalue())))
    assert small.size == (600, 300) and small.mode == "RGBA" and small.getpixel((5, 5))[3] == 0


def test_mondays(gym, run):
    """TODAY in the tests is a Monday."""
    early, late, tuesday = (datetime(2026, 12, d, h) for d, h in ((28, 5), (28, 7), (29, 7)))

    async def work():
        async def count():
            async with db.tx(gym) as c:
                return await reports.recent(c)
        await reporter.mondays(late)
        assert not await count()                         # nobody wished for it
        async with db.tx(gym) as c:
            await reports.save(c, gym, weekly=True)
        await reporter.mondays(early)
        await reporter.mondays(tuesday)
        assert not await count()
        await reporter.mondays(late)
        await reporter.mondays(late)
        (r,) = await count()
        assert r.asked_by is None and str(r.last_day) == "2026-12-27" and r.last_day - r.first_day == timedelta(days=6)
        async with db.tx(gym) as c:
            await reports.failed(c, r.id)
        await reporter.mondays(late)
        assert len(await count()) == 1                   # one that failed does not start for ever
    run(work())


def test_the_figures(gym, run):
    async def work():
        await make(gym, "insert into complaint (tenant, asset, problem, raised_by, status, amount, created_at, closed_at) select %s, a.id, 'loud noise', p.id, 'closed', x.cost, date '2026-12-28' - x.ago, date '2026-12-28' - x.done"
                        " from asset a, person p, (values (3, 1, 1500), (9, 8, 700), (4, 9, 0)) as x(ago, done, cost) where a.tag = 'T1' and p.name = 'Ravi' and x.done < x.ago", gym)
        await make(gym, "insert into activity (tenant, kind, detail, at) select %s, x.kind, x.detail::jsonb, date '2026-12-28' - x.ago + time '10:00' from (values ('call', '{\"seconds\": 100}', 1), ('call', '{\"seconds\": 90}', 2),"
                        " ('call', '{\"seconds\": 9}', 8), ('complaints.report', '{\"by\": \"voice\", \"complaint\": 1}', 1), ('complaints.report', '{\"by\": \"voice\"}', 1), ('complaints.report', '{}', 1)) as x(kind, detail, ago)", gym)
        async with db.tx(gym) as c:
            boss = (await people.managers(c))[0]
            f = await reports.figures(c, boss, await db.today(c))
        assert f["this_week"] == {"reported": 1, "fixed": 1, "still_open": 0, "spent": 1500} and f["week_before"] == {"reported": 1, "fixed": 1, "spent": 700}
        assert [w["spent"] for w in f["last_8_weeks"]][-2:] == [700, 1500] and f["most_repaired_in_8_weeks"][0]["times"] == 2
        assert f["fixed_this_week"][0]["cost"] == 1500 and f["assets"] == 18 and f["cover_ending_soon"][0]["days_left"] == 7
        assert f["voice_calls"] == {"calls": 2, "minutes": 3, "repairs_reported_by_voice": 1, "calls_week_before": 1} and not f["made_up_data"]
        look = {"name": "Pragati Gym", "line": "", "colour": "#c2410c", "logo": ""}
        assert not reports.wrong(said(f), f, look) and not reports.wrong(said(f, "1 / 1"), f, look)
        assert reports.wrong(said(f, "4321"), f, look) and reports.wrong(pdf_of("nothing"), f, look) and reports.wrong(b"no", f, look)
        page_ = template.html(f, look | {"name": "A & <b>"}, WORDS)
        assert "A &amp; &lt;b&gt;" in page_ and "Rs 1,500" in page_ and "<img" not in page_
        assert template.complaints(WORDS, f) == []
        for bad in ({"headline": "We have 4321 open."}, {"summary": "There are seven."}, {"headline": "x" * 111}, {"needs": [{"what": "a", "why": "b"}] * 4}, {"needs": "none"}):
            assert template.complaints(WORDS | bad, f)
    run(work())


def test_rupees_are_written_as_in_india():
    assert [template.money(n) for n in (0, 950, 3350, 114800, 12345678, None)] == ["Rs 0", "Rs 950", "Rs 3,350", "Rs 1,14,800", "Rs 1,23,45,678", "Not noted"]
