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
        assert 0 <= got["spent"] <= sum(x["spent"] for x in things) == 9400 and 0 <= got["closed"] <= 8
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


def test_every_situation_on_the_page_can_be_played(site, run, monkeypatch):  # noqa: F811
    async def work(b):
        got = (await b.get("/demo/state")).json()
        cast = {p["key"] for p in got["people"]}
        for place in (await b.get("/demo/places")).json():
            keys, tags = {p["key"] for p in place["people"]}, {a["tag"] for a in web.places()[place["id"]]["assets"]}
            assert place["question"] and place["scenes"] and (place["name"] != got["place"] or keys == cast)
            story, vendors_here = place["story"], {p["key"] for p in place["people"] if p["role"] == "vendor"}
            assert all(story[k] for k in ("sort", "title", "tale", "trouble")) and set(story["cast"]) == keys
            assert story["follow"] and len(story["inside"]) == (web.PAGE / "index.html").read_text(encoding="utf-8").count('class="here"')
            for s in place["scenes"]:
                assert all(s[k] for k in ("name", "sub", "end", "hand", "onward")) and {s["left"], s.get("right", s["left"])} <= keys
                assert s.get("thing", next(iter(tags))) in tags
                for m in s["moves"]:
                    assert m["tell"] and (m["who"] == s["left"] or m["who"] in vendors_here and s.get("right")) and sum(k in m for k in ("say", "photo", "call", "morning", "report", "later")) == 1
                    assert m.get("later", s["left"]) in keys
                    assert "photo" not in m or (await b.get(f"/demo/papers/{m['photo']}")).status_code == 200
        for part in ("scene.js", "play.js", "inside.js", "cloud.js", "report.js", "mark.svg", "real-test.png", "panel.png"):
            assert (await b.get(f"/page/{part}")).status_code == 200
        assert not [r for r in got["board"]["repairs"] if r["status"] == "closed"]       # the past is not this story
    open_(run, monkeypatch, work)
