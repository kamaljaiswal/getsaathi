"""The admin's answers and documents: who may change them, what is sent as written, and what an agent can look up."""
import json
from pathlib import Path

import httpx
import pytest
from test_steps import CHAT, ROUTES, Talk

from agentkit import drafts
from agentkit import signin as kit
from agentkit.sarvam.embed import Gemma
from agentkit.sarvam.scripted import ScriptedChat, ScriptedRouter
from agentkit.storage import db
from saathi.app import wiring
from saathi.modules import guidance, people
from saathi.modules.guidance import meaning

from tests_panel import begin, browser, site  # noqa: F401

SWITCH = "The main switch is behind the reception desk."
NOTES = b"# Opening\n\nThe evening person locks the back door.\n\n# Water\n\nThe water tank is cleaned on the first Sunday."


class Ready(ScriptedRouter):
    """Like the scripted router, and it matches a question written beforehand by one word of it."""

    async def decide(self, text, questions):
        got = await super().decide(text, questions)
        if "ready" in questions:
            found = next((k for k, q in questions["ready"].items() if k != "none" and "switch" in text and "switch" in q), "none")
            got["ready"] = {found: 0.9}
        return got


async def talk(chat=CHAT):
    return Talk(await wiring.build(lambda: ScriptedChat(rules=chat), Ready(ROUTES)))


def test_an_answer_written_beforehand_is_sent_as_it_is(gym, run):
    async def work():
        t = await talk()
        assert await t.say("where is the main power switch") == [SWITCH]
    run(work())


def test_it_does_not_take_the_place_of_a_report(gym, run):
    async def work():
        t = await talk()
        got = await t.say("T3 is not starting, near the switch")
        assert SWITCH not in got and "Treadmill 3" in got[-1]
    run(work())


def test_a_written_question_is_answered_while_something_is_waiting(gym, run):
    async def work():
        t = await talk()
        await t.say("T3 is not starting")                                  # "Shall I tell FitWorld?" is now open
        got = await t.say("where is the main power switch")
        assert got[0] == SWITCH and len(got) == 2 and "FitWorld" in got[1]   # answered, and asked again
        assert "FitWorld" not in " ".join(await t.say("no"))                 # the question was still the same one
    run(work())


def test_an_answer_and_the_waiting_question_are_one_message(gym, run):
    async def work():
        t = await talk()
        async with db.tx(gym) as c:
            await drafts.start(c, await people.at("console:suresh"), "assets.register", {})
        [got] = await t.say("where is the main power switch", who="suresh")
        assert got.startswith(SWITCH) and "What is it called?" in got and "say no" in got
    run(work())


def test_an_agent_looks_it_up_in_a_document(gym, run):
    async def work():
        t = await talk([(r"tank", ("guidance_search", {"words": "when is the water tank cleaned"}))])
        async with db.tx(gym) as c:
            await guidance.add_document(c, gym, "House notes.md", guidance.passages(guidance.read("notes.md", NOTES)))
        [got] = await t.say("where do they say when the tank gets cleaned")
        assert "House notes.md" in got and "first Sunday" in got
    run(work())


def test_nothing_written_is_said_so(gym, run):
    async def work():
        t = await talk([(r"parking", ("guidance_search", {"words": "parking"}))])
        assert "do not know" in (await t.say("where is parking"))[0]
    run(work())


def test_small_words_do_not_match_an_answer(gym, run):
    async def work():
        async with db.tx(gym) as c:
            await guidance.add_answer(c, gym, "Where is the first aid box?", "At the desk.")
            assert await guidance.like(c, "what to do if the water leaks") == []
            assert await guidance.like(c, "the") == []
            assert "At the desk." in [a.answer for a in await guidance.like(c, "first aid")]
    run(work())


def test_an_admin_adds_and_removes_in_the_panel(site, run):
    async def work():
        async with browser() as b:
            tenant = await begin(b)
            async with db.tx(tenant) as c:
                assert await guidance.answers(c)                # the sample brings some
            r = await b.post("/api/guidance/answers", json={"question": "When do we open?", "answer": "At six."})
            assert r.status_code == 200, r.text
            r = await b.post("/api/guidance/documents?name=notes.md", content=NOTES)
            assert r.status_code == 200, r.text
            page = (await b.get("/api/guidance")).json()
            assert page["answers"][-1]["answer"] == "At six." and page["documents"][0]["title"] == "notes.md"
            for what in ("answers", "documents"):
                assert (await b.post(f"/api/guidance/{what}/{page[what][-1]['id']}/remove")).status_code == 200
            assert (await b.get("/api/guidance")).json()["documents"] == []
            assert (await b.post("/api/guidance/documents?name=photo.jpg", content=b"x")).status_code == 422
            assert (await b.post("/api/guidance/documents?name=a.txt", content=b"x" * 2_000_001)).status_code == 413
    run(work())


def test_staff_may_read_and_not_change(site, run):
    async def work():
        async with browser() as b:
            tenant = await begin(b)
            async with db.tx(tenant) as c:
                await c.execute("update person set role = 'staff', owner = false where name = 'Suresh'")
            assert (await b.get("/api/guidance")).status_code == 200
            assert (await b.post("/api/guidance/answers", json={"question": "Who?", "answer": "Me."})).status_code == 403
            assert (await b.post("/api/guidance/answers/1/remove")).status_code == 403
    run(work())


def test_one_place_never_sees_anothers(site, run):
    async def work():
        async with browser() as b:
            tenant = await begin(b)
            await b.post("/api/guidance/documents?name=notes.md", content=NOTES)
            async with db.tx(site) as c:
                assert await guidance.search(c, "water tank") == []
            async with db.tx(tenant) as c:
                assert await guidance.search(c, "water tank")
    run(work())


def test_long_text_is_cut_and_nothing_is_lost():
    text = "\n\n".join(f"Part {i} " + "word " * 120 for i in range(10))
    parts = guidance.passages(text)
    assert all(len(p) <= 900 for p in parts) and " ".join(parts).split() == text.split()


@pytest.mark.parametrize("name, raw", [("a.docx", b"x"), ("a.txt", b"  "), ("a.txt", b"\xff\xfe\x00"), ("a.pdf", b"not a pdf")])
def test_a_file_that_cannot_be_read_is_refused(name, raw):
    with pytest.raises(guidance.Unreadable):
        guidance.read(name, raw)


def test_an_admin_can_try_a_question_and_staff_cannot(site, run):
    async def work():
        async with browser() as b:
            t = await begin(b)
            async with db.tx(t) as c:
                await guidance.add_document(c, t, "House notes.md", guidance.passages(guidance.read("notes.md", NOTES)))
                ravi = next(p for p in await people.everyone(c) if p.name == "Ravi")
            got = (await b.get("/api/guidance/try", params={"q": "water tank"})).json()
            assert got["passages"][0]["title"] == "House notes.md" and "first Sunday" in got["passages"][0]["body"]
            assert (await b.get("/api/guidance/try", params={"q": "parking"})).json() == {"answers": [], "passages": []}
            b.cookies.set("saathi", await kit.open_session(t, ravi.id))
            assert (await b.get("/api/guidance/try", params={"q": "water tank"})).status_code == 403
    run(work())


class Meanings:
    """Stands in for the embedding model: texts about the same subject lie together."""
    SUBJECTS = (("electricity", "power switch"), ("cartridge", "purifier candle"))

    def __init__(self, fails=False):
        self.fails = fails

    def _of(self, text):
        found = [float(any(w in text.lower() for w in words)) for words in self.SUBJECTS]
        return found if any(found) else [0.0, 0.0]

    async def question(self, words):
        if self.fails:
            raise TimeoutError
        return self._of(words)

    async def passages(self, title, parts):
        if self.fails:
            raise TimeoutError
        return [self._of(p) for p in parts]


def test_a_passage_is_found_by_its_meaning_and_a_code_as_written(site, run):
    async def work():
        async with browser() as b:
            await begin(b)
            meaning.use(Meanings())
            try:
                for name, body in (("a.md", b"The main power switch is behind the desk."), ("b.md", b"Error E4 means a loose sensor.")):
                    assert (await b.post(f"/api/guidance/documents?name={name}", content=body)).json()["told"] == [f"Added {name}."]
                found = lambda q: b.get("/api/guidance/try", params={"q": q})  # noqa: E731
                assert [p["title"] for p in (await found("turn off the electricity")).json()["passages"]] == ["a.md"]
                assert [p["title"] for p in (await found("electricity E4")).json()["passages"]] == ["b.md", "a.md"]
                assert (await found("parking")).json()["passages"] == []
                meaning.use(Meanings(fails=True))                      # the service is down: words still find it
                assert [p["title"] for p in (await found("where is the switch")).json()["passages"]] == ["a.md"]
                told = (await b.post("/api/guidance/documents?name=c.md", content=b"Towels go on Monday.")).json()["told"]
                assert told == ["Added c.md. For now it is found by its words only."]
                meaning.use(Meanings())                                # one with no meaning kept is still found
                assert [p["title"] for p in (await found("when do towels go")).json()["passages"]] == ["c.md"]
            finally:
                meaning.use(None)
    run(work())


def test_the_embedding_model_is_asked_and_its_numbers_made_length_one(run, monkeypatch):
    monkeypatch.setenv("SARVAM_API_KEY", "a stand-in")
    asked = []

    def server(request):
        asked.append(json.loads(request.content))
        return httpx.Response(200, json={"data": [{"index": i, "embedding": [3.0, 4.0]} for i in range(len(asked[-1]["input"]))]})

    async def work():
        model = Gemma(httpx.MockTransport(server))
        assert await model.question("water") == [0.6, 0.8]
        assert len(await model.passages("Rules", ["a"] * 40)) == 40 and [len(a["input"]) for a in asked] == [1, 32, 8]
        assert asked[1]["model"] == "embeddinggemma-2" and asked[1]["input"][0] == "title: Rules | text: a"
    run(work())


def test_a_csv_adds_many_answers_at_once(site, run):
    async def work():
      async with browser() as admin:
        tenant = await begin(admin)

        def send(body, name="answers.csv"):
            return admin.post(f"/api/guidance/answers/csv?name={name}", content=body)

        async def asked():
            return [a["question"] for a in (await admin.get("/api/guidance")).json()["answers"]]

        before = await asked()
        table = "Question,Answer\nWhere is the ladder?,In the store room.\n\"Who waters the plants?\",\"Ravi, on Monday.\"\nWhere is the ladder?,Again.\n".encode("utf-8-sig")
        assert (await send(table)).json()["told"] == ["Added 2 answers."]
        assert (await send(table)).json()["told"] == ["Added 0 answers. 2 already here."]
        assert await asked() == before + ["Where is the ladder?", "Who waters the plants?"]

        for body, name, code in [(b"question,answer\nA fine question?,Fine.\nNo,x\n", "a.csv", 422), (b"q,a\nx,y\n", "a.csv", 422),
                                 (b"question,answer\n", "a.csv", 422), (b"question,answer\n\xff\xfe,no\n", "a.csv", 422),
                                 (b'question,answer\n"never closed,no\n', "a.csv", 422), (table, "a.txt", 422), (b"x" * 200_001, "a.csv", 413)]:
            assert (await send(body, name)).status_code == code, body[:40]
        too_many = "question,answer\n" + "".join(f"Question number {i}?,An answer.\n" for i in range(60))
        assert (await send(too_many.encode())).status_code == 409
        assert await asked() == before + ["Where is the ladder?", "Who waters the plants?"]      # nothing half added
        async with db.tx(tenant) as c:
            await c.execute("update person set role = 'staff', owner = false where name = 'Suresh'")
        assert (await send(table)).status_code == 403
    run(work())


def test_the_example_file_can_be_uploaded(gym, run):
    example = Path(__file__).parents[2] / "web" / "public" / "guidance-example.csv"
    assert len(guidance.pairs(example.name, example.read_bytes())) == 5


def test_a_written_answer_must_be_about_what_they_name():
    from types import SimpleNamespace as A

    from saathi.app.questions import fits, named
    cctv, rack = A(question="How long is CCTV recording kept?"), A(question="May we move the squat rack?")
    names = {"CCTV camera", "Squat rack", "FitWorld"}
    assert fits([cctv, rack], named("what is the status of the CCTV camera?", names)) == []
    assert fits([cctv, rack], named("can we move the Squat Rack", names)) == [rack]
    assert fits([cctv, rack], named("how long is cctv kept", names)) == [cctv, rack]
    assert fits([cctv, rack], named("when is fitworld coming", names)) == []
