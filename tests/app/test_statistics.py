"""Home, the page of one thing and the guided story, in a copy that has repairs of the past."""
from tests_panel import begin, browser, site  # noqa: F401

from saathi.app import web


def open_(run, monkeypatch, work):
    async def inside():
        monkeypatch.setattr(web, "HISTORY", True)
        async with browser() as b:
            await begin(b)
            await work(b)
    run(inside())


def test_home_counts_what_the_things_say(site, run, monkeypatch):  # noqa: F811
    async def work(b):
        home, things = (await b.get("/api/home")).json(), (await b.get("/api/assets")).json()["assets"]
        got = home["figures"]
        assert got["total"] == sum(x["total"] for x in things) and home["counts"]["open"] == 1
        assert got["most"][0]["n"] == max(x["n"] for x in got["most"]) and got["most"][0]["name"].startswith("Treadmill")
        assert 0 <= got["spent"] <= sum(x["spent"] for x in things) == 8050 and 0 <= got["closed"] <= 6
    open_(run, monkeypatch, work)


def test_the_life_of_one_thing(site, run, monkeypatch):  # noqa: F811
    async def work(b):
        id = next(x["id"] for x in (await b.get("/api/assets")).json()["assets"] if x["tag"] == "T1")
        one = (await b.get(f"/api/assets/{id}")).json()
        told = [e["what"] for e in one["life"]]
        assert told[-1] == "Warranty with FitWorld began" or told[-1] == "Bought from Metro Supplies"
        assert "Repaired by FitWorld: loud noise" in told and "Warranty with FitWorld ended" in told
        assert one["life"][-1]["on"] == one["bought"] and one["serial"] == "SAMPLE-T1001" and one["model"]
        assert sum(e["amount"] or 0 for e in one["life"]) == one["money"]["total"]
    open_(run, monkeypatch, work)


def test_every_step_of_the_story_can_be_played(site, run, monkeypatch):  # noqa: F811
    async def work(b):
        got = (await b.get("/demo/state")).json()
        cast = {p["key"] for p in got["people"]}
        assert len(got["tour"]) == 9 and all(s["stage"] and s["then"] and (s.get("page") == "checks" or s["who"] in cast and s["say"]) for s in got["tour"])
        assert (await b.get("/page/tour.js")).status_code == 200
        assert not [r for r in got["board"]["repairs"] if r["status"] == "closed"]       # the past is not this story
    open_(run, monkeypatch, work)
