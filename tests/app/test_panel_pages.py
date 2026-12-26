"""The panel's Assets and Repairs. Staff see no price and only their own reports; nobody sees another place."""
from agentkit import signin as kit
from agentkit.storage import db
from saathi.modules import people

from tests_panel import begin, browser, make, site  # noqa: F401


async def as_staff(b, tenant):
    async with db.tx(tenant) as c:
        ravi = next(p for p in await people.everyone(c) if p.name == "Ravi")
    b.cookies.set("saathi", await kit.open_session(tenant, ravi.id))


def by(things, name):
    return next(x for x in things if x["name"] == name)


def test_the_list(site, run):  # noqa: F811
    async def work():
        async with browser() as b:
            t = await begin(b)
            got = (await b.get("/api/assets")).json()["assets"]
            assert [a["tag"] for a in got] == ["T1", "T2", "T3", "AC1", "W1", "CB1", "CB2", "CT1", "BP1", "SR1", "CM1", "LP1", "DB1", "KB1", "GB1", "CC1", "MS1", "LK1"]
            assert got[0]["cover"] is None and got[0]["ended"].startswith("Warranty ended ")
            t3, ac, w1 = by(got, "Treadmill 3"), by(got, "Hall AC"), by(got, "Water purifier")
            assert (t3["state"], t3["call"], t3["broken"], t3["ending"], t3["spent"]) == ("With vendor", "FitWorld", True, False, 0)
            assert t3["cover"].startswith("Warranty to ") and ac["cover"].startswith("AMC to ") and ac["ending"]
            assert (w1["state"], w1["call"], w1["cover"], w1["broken"]) == ("Working", None, None, False)
            await make(t, "update complaint set status = 'fixed'")
            t3 = by((await b.get("/api/assets")).json()["assets"], "Treadmill 3")
            assert (t3["state"], t3["broken"]) == ("Ready to close", False)        # it works; it only waits to be closed
            await make(t, "update complaint set status = 'closed', closed_at = now(), amount = 450")
            t3 = by((await b.get("/api/assets")).json()["assets"], "Treadmill 3")
            assert (t3["state"], t3["spent"]) == ("Working", 450)
    run(work())


def test_pictures(site, run):  # noqa: F811
    async def work():
        async with browser() as b:
            await begin(b)
            got = (await b.get("/api/assets")).json()["assets"]
            for a in got:
                r = await b.get(f"/api/pictures/{a['photo']}")
                assert (r.status_code, r.headers["content-type"]) == (200, "image/jpeg")
            assert (await b.get("/api/pictures/..%2Fgym.yaml")).status_code == 404
    run(work())


def test_one_thing(site, run):  # noqa: F811
    async def work():
        async with browser() as b:
            t = await begin(b)
            ids = {a["name"]: a["id"] for a in (await b.get("/api/assets")).json()["assets"]}
            got = (await b.get(f"/api/assets/{ids['Treadmill 3']}")).json()
            assert got["call"] == "FitWorld" and "warranty until" in got["why"] and "except the belt" in got["why"]
            [paper] = got["papers"]
            assert paper["stands"] == "In force" and paper["lines"] == [{"k": "Belt", "v": "Not covered"}, {"k": "Everything else", "v": "Covered"}]
            assert [x["problem"] for x in got["open"]] == ["not starting"] and got["closed"] == []
            bare = (await b.get(f"/api/assets/{ids['Water purifier']}")).json()
            assert bare["call"] is None and bare["papers"] == [] and "no warranty or AMC" in bare["why"]
            await make(t, "update contract set ends = date '2026-12-01'")
            old = (await b.get(f"/api/assets/{ids['Treadmill 3']}")).json()
            assert old["papers"][0]["stands"] == "Ended" and old["call"] is None
            await make(t, "update contract set ends = date '2027-12-01', covers_rest = null")
            await make(t, "update vendor set messages_ok_at = null")
            shy = (await b.get(f"/api/assets/{ids['Treadmill 3']}")).json()
            assert "please call them" in shy["why"] and shy["papers"][0]["lines"][-1]["v"] == "The paper does not say"
            assert (await b.get("/api/assets/999999")).status_code == 404
    run(work())


def test_repairs(site, run):  # noqa: F811
    async def work():
        async with browser() as b:
            t = await begin(b)
            [x] = (await b.get("/api/repairs")).json()["open"]
            assert (x["name"], x["step"], x["remind"], x["close"], x["done"]) == ("Treadmill 3", 2, "Remind FitWorld", True, False)
            assert x["text"].startswith("Reported by Ravi on ") and "FitWorld was told" in x["text"] and "amount" not in x
            for sql, step, remind in [
                    ("update complaint set status = 'visit', visit_day = date '2026-12-29'", 2, None),      # they are due
                    ("update complaint set visit_day = date '2026-12-27'", 2, "Remind FitWorld"),
                    ("update complaint set status = 'refused'", 1, "Remind FitWorld"),
                    ("update complaint set status = 'fixed'", 3, None)]:
                await make(t, sql)
                [x] = (await b.get("/api/repairs")).json()["open"]
                assert (x["step"], x["remind"]) == (step, remind)
                assert ("was to come on 27 December" in x["text"]) == ("-27" in sql)
            await make(t, "update complaint set status = 'closed', closed_at = now(), amount = 450")
            got = (await b.get("/api/repairs")).json()
            assert got["open"] == [] and (got["closed"][0]["amount"], got["closed"][0]["though_covered"], got["closed"][0]["close"]) == (450, True, False)
            await make(t, "update complaint set status = 'cancelled'")
            assert (await b.get("/api/repairs")).json()["closed"] == []
    run(work())


def test_staff_see_no_price_and_only_their_own(site, run):  # noqa: F811
    async def work():
        async with browser() as b:
            t = await begin(b)
            await make(t, "insert into complaint (tenant, asset, problem, raised_by, status, amount, closed_at) select tenant, id, 'a secret fault',"
                          " (select id from person where name = 'Suresh'), 'closed', 777, now() from asset where tag = 'T1'")
            await make(t, "insert into complaint (tenant, asset, problem, raised_by) select tenant, id, 'a secret fault',"
                          " (select id from person where name = 'Suresh') from asset where tag = 'T2'")
            await as_staff(b, t)
            listed = await b.get("/api/assets")
            assert by(listed.json()["assets"], "Treadmill 2")["broken"] and not any("spent" in a for a in listed.json()["assets"])
            texts = [listed.text, (await b.get("/api/repairs")).text] + [(await b.get(f"/api/assets/{a['id']}")).text for a in listed.json()["assets"]]
            assert not any(bad in text for text in texts for bad in ("777", "secret", "amount", "spent"))
            [mine] = (await b.get("/api/repairs")).json()["open"]
            assert mine["text"].startswith("Reported by you") and mine["remind"] is None and mine["close"] is False
    run(work())


def test_not_another_place_and_not_without_signing_in(site, run):  # noqa: F811
    async def work():
        async with browser() as b, browser("10.0.0.8") as other, browser() as nobody:
            await begin(b)
            await begin(other)
            theirs = (await other.get("/api/assets")).json()["assets"][0]["id"]
            assert (await b.get(f"/api/assets/{theirs}")).status_code == 404
            for path in ("/api/assets", f"/api/assets/{theirs}", "/api/repairs"):
                assert (await nobody.get(path)).status_code == 401
    run(work())


def test_a_thing_and_its_paper_are_added_from_the_panel(site, run):  # noqa: F811
    async def work():
        async with browser() as b:
            await begin(b)

            async def say(q, words):
                return (await b.post(f"/api/questions/{q['id']}", json={"version": q["version"], "say": "words", "text": words})).json()
            q = (await b.post("/api/questions", json={"do": "add"})).json()["question"]
            for words in ("generator", "behind the desk"):
                q = (await say(q, words))["question"]
            assert "Generator behind the desk" in q["text"]
            done = (await b.post(f"/api/questions/{q['id']}", json={"version": q["version"], "say": "yes"})).json()
            assert "Added: Generator" in done["told"][0]
            new = by((await b.get("/api/assets")).json()["assets"], "Generator")
            q = (await b.post("/api/questions", json={"do": "cover", "asset": new["id"]})).json()["question"]
            assert q["text"] == "Is it a warranty or an AMC, for Generator?"
            for words in ("warranty", "PowerCo", "31 March 2030", "belt"):
                q = (await say(q, words))["question"]
            assert "until 31 March 2030. It covers everything except belt" in q["text"]
            await b.post(f"/api/questions/{q['id']}", json={"version": q["version"], "say": "yes"})
            [paper] = (await b.get(f"/api/assets/{new['id']}")).json()["papers"]
            assert paper["title"] == "PowerCo, warranty" and paper["to"] == "31 Mar 2030"
            assert "PowerCo" not in str((await b.get("/demo/state")).json()["people"])        # a new vendor has no chat
            assert (await b.post("/api/questions", json={"do": "cover", "asset": 999999})).status_code == 404
    run(work())


def test_staff_may_ask_for_a_new_thing(site, run):  # noqa: F811
    async def work():
        async with browser() as b:
            t = await begin(b)
            await as_staff(b, t)
            assert (await b.post("/api/questions", json={"do": "add"})).status_code == 200
    run(work())


def test_what_became_of_the_message_to_the_vendor(site, run):  # noqa: F811
    async def work():
        async with browser() as b:
            t = await begin(b)

            async def says():
                return (await b.get("/api/repairs")).json()["open"][0]["sent"]
            assert (await says())["text"].startswith("Message to FitWorld: ")
            for state, error, tone, words in [("queued", None, "grey", "waiting to be sent"), ("accepted", None, "grey", ": sent at "), ("delivered", None, "good", ": delivered at "),
                                              ("read", None, "good", ": read at "), ("unknown", None, "warn", "may not have arrived"),
                                              ("failed", "131047", "bad", "in the last 24 hours"), ("failed", "1", "bad", "Please call them.")]:
                await make(t, "update outbound set state = %s, error = %s where about ? 'request'", state, error)
                got = await says()
                assert got["tone"] == tone and words in got["text"]
            await make(t, "update complaint set status = 'fixed'")
            assert await says() is None
            await make(t, "update complaint set status = 'told'")
            await as_staff(b, t)
            assert await says() is None                  # what we write to vendors is for admins
    run(work())


def test_how_much_is_no_yes_or_no(site, run):  # noqa: F811
    """"No" once meant that they charged nothing, and closed it."""
    async def work():
        async with browser() as b:
            await begin(b)
            x = (await b.get("/api/repairs")).json()["open"][0]
            q = (await b.post("/api/questions", json={"do": "close", "complaint": x["id"]})).json()["question"]
            assert q["buttons"] and q["words"]
            q = (await b.post(f"/api/questions/{q['id']}", json={"version": q["version"], "say": "yes"})).json()["question"]
            assert q["text"] == "How much did FitWorld charge for Treadmill 3? It is under FitWorld's warranty." and q["words"] and not q["buttons"]
            got = (await b.post(f"/api/questions/{q['id']}", json={"version": q["version"], "say": "no"})).json()
            assert got == {"question": None, "told": ["Okay, I have not done anything."]}
            assert len((await b.get("/api/repairs")).json()["open"]) == 1
    run(work())


def test_a_vendor_is_asked_from_the_page(site, run):  # noqa: F811
    async def work():
        async with browser() as b:
            t = await begin(b)
            await make(t, "update complaint set status = 'open', vendor = null, contract = null, told_at = null")
            [x] = (await b.get("/api/repairs")).json()["open"]
            assert (x["ask"], x["remind"], x["need"]["kind"]) == (True, None, "No vendor")
            assert (await b.get("/api/home")).json()["needs"][0]["ask"]
            q = (await b.post("/api/questions", json={"do": "ask", "complaint": x["id"]})).json()["question"]
            assert "FitWorld will get this message" in q["text"] and q["buttons"]
            await b.post(f"/api/questions/{q['id']}", json={"version": q["version"], "say": "yes"})
            [x] = (await b.get("/api/repairs")).json()["open"]
            assert (x["ask"], x["vendor"]) == (False, "FitWorld")
            q = (await b.post("/api/questions", json={"do": "close", "complaint": x["id"]})).json()["question"]
            got = (await b.post(f"/api/questions/{q['id']}", json={"version": q["version"], "say": "words", "text": "cancel"})).json()
            assert got["question"] is None                       # "Leave it"
            q = (await b.post("/api/questions", json={"do": "close", "complaint": x["id"]})).json()["question"]
            q = (await b.post(f"/api/questions/{q['id']}", json={"version": q["version"], "say": "yes"})).json()["question"]
            assert q["quick"] == ["Nothing", "I don't know"]
            await b.post(f"/api/questions/{q['id']}", json={"version": q["version"], "say": "words", "text": "Nothing"})
            assert (await b.get("/api/repairs")).json()["closed"][0]["amount"] == 0
            await make(t, "update vendor set messages_ok_at = null")
            await make(t, "update complaint set status = 'open', vendor = null, closed_at = null")
            assert not (await b.get("/api/repairs")).json()["open"][0]["ask"]             # nobody to ask
    run(work())
