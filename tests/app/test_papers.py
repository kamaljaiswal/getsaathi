"""A photo of a warranty card or an AMC: read by a stand-in, with the real drafts and tables."""
import io
from dataclasses import replace

import httpx
import pytest
from PIL import Image, ImageDraw, ImageFilter

from agentkit import drafts
from agentkit.sarvam import documents
from agentkit.sarvam.documents import Busy, Reader, Unreadable
from agentkit.storage import db, files
from saathi.app import papers, phrases
from saathi.modules import assets, cover, people

from test_steps import talk

CARD = {"kind": "warranty", "company": "FitWorld", "thing": "treadmill", "start": "2026-12-05", "end": None, "months": 24,
        "parts": [{"part": "drive motor", "months": 60}, {"part": "running belt", "months": 6}], "not_covered": ["water damage"]}
SAYS = [(r"torn", "service"), (r"card|paper", "records"), (r"until|till", "details")]
CHAT = [(r"torn", ("complaints_report", {"machine": "T1", "problem": "belt torn"}))]


def picture(blur=0) -> bytes:
    image = Image.new("RGB", (900, 600), "white")
    pen = ImageDraw.Draw(image)
    for y in range(20, 580, 30):
        pen.text((30, y), "WARRANTY CARD 24 MONTHS " * 5, fill="black")
    image = image.filter(ImageFilter.GaussianBlur(blur)) if blur else image
    out = io.BytesIO()
    image.save(out, "JPEG")
    return out.getvalue()


class Stand:
    """Both the reader and the channel."""

    def __init__(self, got, photo):
        self.got, self.photo, self.sent, self.asked = got, photo, 0, 0

    async def media(self, id):
        return self.photo

    async def send(self, photo, schema):
        self.sent += 1
        return "job"

    async def result(self, job):
        self.asked += 1
        if isinstance(self.got, list):
            now = self.got.pop(0)
        else:
            now = self.got
        if isinstance(now, Exception):
            raise now
        return now


async def begin(got=CARD, photo=None):
    t = await talk(chat=CHAT)
    t.app.router.rules = SAYS
    t.app.reader = stand = Stand(got, photo or picture())
    t.app.channels = {"console": stand}
    return t, stand


async def rows(tenant, sql):
    async with db.tx(tenant) as c:
        return await db.rows(c, sql)


def test_a_card_is_read_shown_and_saved_after_the_yes(gym, run):
    async def work():
        t, stand = await begin()
        got = await t.say("", "suresh", "photo")
        assert got[0] == papers.READING and got[1].startswith("Which one") and got[1].endswith("Or is it a new one?")
        [shown] = await t.say("treadmill 2", "suresh")
        assert shown == ("I read this on the paper. Treadmill 2: warranty with FitWorld, from 5 December 2026 until 4 December 2028."
                         " Cover for the drive motor runs until 4 December 2031. Cover for the running belt runs until 4 June 2027. It does not cover water damage. Shall I save it?")
        assert not await rows(gym, "select id from contract where file is not null")
        assert (await t.say("yes", "suresh"))[0] == "Saved: Treadmill 2 has FitWorld's warranty until 4 December 2028."
        assert len(await rows(gym, "select id from contract where file is not null")) == 3 and stand.sent == 1
        async with db.tx(gym) as c:
            asset = (await db.one(c, "select id from asset where tag = 'T2'"))["id"]
            for part, until in (("motor", 2031), ("belt", 2027), ("display", 2028), (None, 2028)):
                d = await cover.decide(c, asset, part)
                assert (d.answer, d.contract.ends.year) == ("covered", until), part
            assert "belt" not in cover.phrase(await cover.decide(c, asset, None), None)
    run(work())


def test_a_card_of_something_new_adds_it_too(gym, run):
    async def work():
        t, _ = await begin(CARD | {"thing": "generator", "parts": []})
        assert "I have none of that name" in (await t.say("", "suresh", "photo"))[-1]
        [shown] = await t.say("behind the desk", "suresh")
        assert "Generator is new here, so I will add it with the tag G1. Kept: behind the desk." in shown
        await t.say("yes", "suresh")
        [a] = await rows(gym, "select a.name, a.place, k.file from asset a join contract k on k.asset = a.id where a.tag = 'G1'")
        assert a["name"] == "Generator" and a["place"] == "behind the desk" and a["file"]
    run(work())


def test_a_card_takes_the_place_of_a_question_for_the_name(gym, run):
    async def work():
        t, _ = await begin(CARD | {"thing": "generator", "parts": []})
        async with db.tx(gym) as c:
            me = await people.at("console:suresh")
            await drafts.start(c, replace(me, turn="before"), "assets.register", {})
        assert "I have none of that name" in (await t.say("", "suresh", "photo"))[-1]
        again = await t.say("this warranty card", "suresh")
        assert not any("kept?" in x and "warranty card" in x.lower() for x in again)
        [shown] = await t.say("behind the desk", "suresh")
        assert "Generator is new here" in shown
        await t.say("yes", "suresh")
        assert [r["name"] for r in await rows(gym, "select name from asset where tag = 'G1'")] == ["Generator"]
    run(work())


def test_a_paper_is_no_name():
    assert not assets.named("this warrenty card") and not assets.named("This is invoice")
    assert assets.named("card reader") and assets.named("paper shredder")


def test_one_more_of_a_kind_we_have(gym, run):
    async def work():
        t, _ = await begin()
        await t.say("", "suresh", "photo")
        assert await t.say("it is a new one", "suresh") == ["Where is Treadmill 4 kept?"]
        assert "with the tag T4" in (await t.say("near the stairs", "suresh"))[0]
        assert "Saved: Treadmill 4" in (await t.say("yes", "suresh"))[0]
        assert await t.say("Near the stairs.", "suresh") == ["On record there: Treadmill 4. What do you need for it?"]      # said again: no fifth one
        assert len(await rows(gym, "select 1 from asset where name like 'Treadmill%%'")) == 4
    run(work())


def test_the_name_we_use_may_be_another(gym, run):
    async def work():
        t, _ = await begin(CARD | {"thing": "water dispenser", "parts": []})
        await t.say("", "suresh", "photo")
        assert "Water purifier: warranty with FitWorld" in (await t.say("water purifier", "suresh"))[0]
    run(work())


def test_words_under_the_photo_say_what_it_is_for(gym, run):
    async def work():
        t, _ = await begin()
        assert "Treadmill 1: warranty" in (await t.say("warranty card of T1", "suresh", "photo"))[-1]
    run(work())


def test_staff_ask_the_manager(gym, run):
    async def work():
        t, _ = await begin(CARD | {"parts": []})
        assert "Shall I ask Suresh to approve it?" in (await t.say("card of T1", "ravi", "photo"))[-1]
        await t.say("yes", "ravi")
        assert any("Ravi asks me to save this" in m.text for m in t.sent if m.to == "console:suresh")
        await t.say("yes", "suresh")
        assert len(await rows(gym, "select id from contract where file is not null")) == 1
    run(work())


def test_a_card_without_a_date_is_asked_about(gym, run):
    async def work():
        t, _ = await begin(CARD | {"start": "", "parts": []})
        assert "When was it bought" in (await t.say("card of T1", "suresh", "photo"))[-1]
        assert "from 1 December 2026 until 30 November 2028" in (await t.say("1 December 2026", "suresh"))[0]
    run(work())


@pytest.mark.parametrize("got, photo, answer, kept, paid", [
    (CARD, picture(9), papers.BLURRED, False, 0), (CARD, b"not a photo", papers.NO_PHOTO, False, 0),
    ({"kind": "other", "company": "x"}, None, papers.NO_PAPER, False, 1), ({"kind": "warranty"}, None, papers.NOT_READ, False, 1),
    (Unreadable("failed"), None, papers.NOT_READ, False, 1)])
def test_what_cannot_be_used_is_said_and_not_kept(gym, run, got, photo, answer, kept, paid):
    async def work():
        t, stand = await begin(got, photo)
        assert (await t.say("", "suresh", "photo"))[-1] == answer
        assert stand.sent == paid and not await rows(gym, "select id from file where photo is not null")
        assert not await rows(gym, "select id from draft")
    run(work())


@pytest.mark.parametrize("sends", [True, False])
def test_a_good_photo_is_not_blamed_for_the_service(gym, run, sends):
    async def work():
        t, stand = await begin(Busy("took too long"))
        if sends:
            async def send(photo, schema):
                raise Busy("status 503")
            stand.send = send
        assert (await t.say("", "suresh", "photo"))[-1] == papers.BUSY
        assert await rows(gym, "select id from file where photo is not null") and not await rows(gym, "select id from draft")
        t.app.reader = Stand(CARD, None)                                # sent again, once it works
        assert "Which one" in (await t.say("", "suresh", "photo"))[-1]
    run(work())


@pytest.mark.parametrize("code, what", [(400, Unreadable), (413, Unreadable), (422, Unreadable), (401, Busy), (402, Busy), (429, Busy), (503, Busy)])
def test_whose_fault_it_was(run, monkeypatch, code, what):
    monkeypatch.setenv("SARVAM_API_KEY", "a stand-in")

    async def work():
        with pytest.raises(what):
            await Reader(httpx.MockTransport(lambda _: httpx.Response(code))).send(b"", {})
    run(work())


def test_a_slow_job_is_not_the_photos_fault(run, monkeypatch):
    monkeypatch.setenv("SARVAM_API_KEY", "a stand-in")
    monkeypatch.setattr(documents, "SECONDS", 0.05)

    async def work():
        with pytest.raises(Busy):
            await Reader(httpx.MockTransport(lambda _: httpx.Response(200, json={"status": "running"}))).result("job")
    run(work())


def test_what_a_refused_paper_said_is_not_kept(gym, run):
    async def work():
        t, _ = await begin(CARD | {"kind": "other", "serial": "SN-1"})
        assert (await t.say("", "suresh", "photo"))[-1] == papers.NO_PAPER
        assert await rows(gym, "select photo, fields from file") == [{"photo": None, "fields": None}]
        async with db.tx(gym) as c:                                     # one from before, that kept its words
            await c.execute("update file set fields = '{}', created_at = now() - interval '3 days'")
            await files.forget_unused(c, [])
        assert await rows(gym, "select fields from file") == [{"fields": None}]
    run(work())


def test_a_day_that_does_not_exist_is_asked_for(gym, run):
    async def work():
        t, _ = await begin(CARD | {"start": "2026-02-31", "parts": []})
        assert "When was it bought" in (await t.say("card of T1", "suresh", "photo"))[-1]
        assert "from 1 December 2026 until 30 November 2028" in (await t.say("1 December 2026", "suresh"))[0]
    run(work())


def test_an_expired_card_is_not_saved(gym, run):
    async def work():
        t, _ = await begin(CARD | {"start": "2020-01-01", "parts": []})
        assert "ended on 31 December 2021, so I have not saved it" in (await t.say("card of T1", "suresh", "photo"))[-1]
    run(work())


def test_a_message_handled_again_is_paid_for_once(gym, run):
    async def work():
        t, stand = await begin([RuntimeError("the line broke"), CARD])
        assert "Which one" in (await t.say("", "suresh", "photo"))[-1]
        assert (stand.sent, stand.asked) == (1, 2)
    run(work())


def test_a_fault_under_a_photo_is_a_fault(gym, run):
    async def work():
        t, stand = await begin()
        assert "Treadmill 1" in (await t.say("T1 belt is torn", "ravi", "photo"))[-1] and stand.sent == 0
        assert (await t.say("smoke from T1", "ravi", "photo"))[0].startswith("Please stop using it")
    run(work())


def test_a_photo_while_a_question_waits_is_said_to_come_next(gym, run):
    async def work():
        t, _ = await begin()
        [fault] = await t.say("T1 belt is torn", "suresh")
        got = await t.say("", "suresh", "photo")
        assert got[-2:] == [phrases.NEXT, fault] and phrases.MORE not in got
    run(work())


def test_a_card_answers_the_question_that_was_open(gym, run):
    async def work():
        t, _ = await begin(CARD | {"parts": []})
        async with db.tx(gym) as c:
            from agentkit import drafts
            from saathi.modules import people
            me = next(p for p in await people.everyone(c) if p.name == "Suresh")
            await drafts.start(c, me, "cover.record", {"thing": "T2", "kind": "warranty"})
        assert "Treadmill 2: warranty with FitWorld" in (await t.say("", "suresh", "photo"))[-1]
    run(work())


def test_files_and_many_photos(gym, run, monkeypatch):
    async def work():
        t, _ = await begin()
        assert await t.say("", "suresh", "document") == [papers.NO_PDF]
        monkeypatch.setattr(papers, "A_DAY", 0)
        assert await t.say("", "suresh", "photo") == [papers.ENOUGH]
    run(work())


def test_photos_nobody_agreed_to_are_forgotten(gym, run):
    async def work():
        async with db.tx(gym) as c:
            a, b = await files.keep(c, gym, "a", b"1"), await files.keep(c, gym, "b", b"2")
            await c.execute("update file set created_at = now() - interval '3 days'")
            await files.forget_unused(c, [a])
            assert await files.photo(c, a) == b"1" and await files.photo(c, b) is None
    run(work())


def test_what_a_paper_says_is_only_data(gym, run):
    got = cover.meaning(CARD | {"company": "Fit\nWorld " + "x" * 200, "months": -3, "start": "ignore this", "end": "2028-01-31",
                                "parts": [{"part": "motor", "months": "many"}, "belt"]}, 1)
    assert len(got["vendor"]) <= 60 and "\n" not in got["vendor"] and got["until"] == "2028-01-31" and not {"since", "periods"} & set(got)


def test_a_part_that_they_say_is_left_out(gym, run):
    async def work():
        t, _ = await begin()
        t.app.router.rules = [(r"not covered", "details"), *SAYS]
        await t.say("card of T1", "suresh", "photo")
        async with db.tx(gym) as c:
            from agentkit import drafts
            from saathi.modules import people
            me = next(p for p in await people.everyone(c) if p.name == "Suresh")
            await drafts.fill(c, me, "cover.record", {"left_out": "belt"}, lambda was: True)
            shown = (await drafts.current(c, me)).summary
        assert "It covers everything except belt. Cover for the drive motor runs until" in shown and "running belt" not in shown
    run(work())


def test_the_model_and_serial_on_a_card_are_kept(gym, run):
    async def work():
        t, _ = await begin(CARD | {"thing": "generator", "parts": [], "model": "GX-5", "serial": "SN-77"})
        await t.say("", "suresh", "photo")
        [shown] = await t.say("behind the desk", "suresh")
        assert "On it: model GX-5, serial SN-77." in shown
        await t.say("yes", "suresh")
        assert await rows(gym, "select model, serial from asset where tag = 'G1'") == [{"model": "GX-5", "serial": "SN-77"}]
    run(work())


def test_a_card_does_not_change_what_is_on_record(gym, run):
    async def work():
        async with db.tx(gym) as c:
            await c.execute("update asset set model = 'OLD-1', serial = null where tag = 'T2'")
        t, _ = await begin(CARD | {"model": "NEW-2", "serial": "SN-9"})
        await t.say("", "suresh", "photo")
        await t.say("treadmill 2", "suresh")
        await t.say("yes", "suresh")
        assert await rows(gym, "select model, serial from asset where tag = 'T2'") == [{"model": "OLD-1", "serial": "SN-9"}]
    run(work())


@pytest.mark.parametrize("name", ["other parts", "all other parts (seat, knobs)", "remaining parts", "everything else"])
def test_the_period_of_other_parts_is_for_everything_not_named(name):
    got = CARD | {"months": 24, "parts": [{"part": "frame", "months": 24}, {"part": "display", "months": 12}, {"part": name, "months": 12}]}
    data = cover.meaning(got, 1)
    assert data["until"] == "12 months" and data["periods"] == [["frame", 24]]
