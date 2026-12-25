"""Photos in the simulation and the panel: only their own people see them, and there is a limit."""
from agentkit.storage import db
from saathi.app import web
from saathi.app.main import app

from test_papers import CARD, Stand, picture
from test_web import ready, say, site, visitor, work_off  # noqa: F401

JPEG = {"Content-Type": "image/jpeg"}


async def begin():
    await ready()
    app.state.talk.reader = Stand(CARD | {"parts": []}, None)


def test_a_card_on_the_page_and_in_the_panel(site, run):  # noqa: F811
    async def work():
        await begin()
        async with visitor() as v, visitor("10.0.0.2") as other:
            for one in (v, other):
                await one.post("/demo/start", json={"place": "gym"})
            assert (await v.post("/demo/photo?who=suresh&text=card of T1", content=picture(), headers=JPEG)).json() == {"left": 39}
            await work_off()
            talk = (await v.get("/demo/state")).json()["talk"]
            mine = next(m for m in talk if m["mine"])
            assert mine["photo"] and "Treadmill 1: warranty with FitWorld" in talk[-1]["text"]
            seen = await v.get(f"/demo/photo/{mine['photo']}")
            assert seen.status_code == 200 and seen.content[:2] == b"\xff\xd8" and "no-store" in seen.headers["cache-control"]
            assert (await other.get(f"/demo/photo/{mine['photo']}")).status_code == 404
            async with visitor("10.0.0.3") as nobody:
                assert (await nobody.get(f"/demo/photo/{mine['photo']}")).status_code == 404
            await say(v, "suresh", "yes")
            for one in (v, other):
                assert (await one.post("/demo/panel", headers={"X-Saathi": "1"})).status_code == 200
            t1 = next(a for a in (await v.get("/api/assets")).json()["assets"] if a["tag"] == "T1")
            [paper] = [p for p in (await v.get(f"/api/assets/{t1['id']}")).json()["papers"] if p["file"]]      # not the ended one
            assert (await v.get(f"/api/files/{paper['file']}")).content[:2] == b"\xff\xd8"
            assert (await other.get(f"/api/files/{paper['file']}")).status_code == 404
        async with visitor() as nobody:
            assert (await nobody.get(f"/api/files/{paper['file']}")).status_code == 401
    run(work())


def test_what_is_not_taken(site, run, monkeypatch):  # noqa: F811
    async def work():
        await begin()
        async with visitor() as v:
            to = "/demo/photo?who=suresh"
            assert (await v.post(to, content=picture(), headers=JPEG)).status_code == 401
            await v.post("/demo/start", json={"place": "gym"})
            assert (await v.post(to, content=b"<svg/>", headers=JPEG)).status_code == 422
            assert (await v.post(to, content=picture(), headers={"Content-Type": "text/plain"})).status_code == 415
            assert (await v.post("/demo/photo?who=nobody", content=picture(), headers=JPEG)).status_code == 404
            monkeypatch.setattr(web, "PHOTOS", 1)
            assert (await v.post(to, content=picture(), headers=JPEG)).status_code == 200
            assert (await v.post(to, content=picture(), headers=JPEG)).status_code == 429
            monkeypatch.setattr(web.photos, "BIGGEST", 10)
            assert (await v.post(to, content=picture(), headers=JPEG)).status_code == 413
            assert (await v.get("/demo/papers/warranty-card.png")).status_code == 200
            assert (await v.get("/demo/papers/..%2Fgym.yaml")).status_code == 404
        async with db.tx() as c:                         # without a place, no photo can be read
            assert (await db.one(c, "select count(*) as n from file"))["n"] == 0
    run(work())


def test_one_paper_is_one_box(site, run):  # noqa: F811
    async def work():
        await begin()
        app.state.talk.reader = Stand(CARD, None)
        async with visitor() as v:
            await v.post("/demo/start", json={"place": "gym"})
            await v.post("/demo/photo?who=suresh&text=card of T1", content=picture(), headers=JPEG)
            await work_off()
            await say(v, "suresh", "yes")
            await v.post("/demo/panel", headers={"X-Saathi": "1"})
            t1 = next(a for a in (await v.get("/api/assets")).json()["assets"] if a["tag"] == "T1")
            [paper] = [p for p in (await v.get(f"/api/assets/{t1['id']}")).json()["papers"] if p["file"]]      # not the ended one
        lines = {x["k"]: x["v"] for x in paper["lines"]}
        assert paper["to"] == "4 Dec 2028" and lines["Drive motor"] == "Covered to 4 Dec 2031" and lines["Running belt"] == "Covered to 4 Jun 2027"
    run(work())
