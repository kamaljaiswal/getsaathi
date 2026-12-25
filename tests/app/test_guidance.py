"""The admin's answers and documents: who may change them, what is sent as written, and what an agent can look up."""
import pytest
from test_steps import CHAT, ROUTES, Talk

from agentkit import signin as kit
from agentkit.sarvam.scripted import ScriptedChat, ScriptedRouter
from agentkit.storage import db
from saathi.app import wiring
from saathi.modules import guidance, people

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
