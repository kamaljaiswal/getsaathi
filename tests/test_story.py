"""The story in the video, with a scripted model. Part 1: from "it is not starting" to the vendor being told."""
from itertools import count

from agentkit.messages import Inbound
from agentkit.sarvam.scripted import ScriptedChat, ScriptedRouter
from agentkit.storage import db, inbox, outbox
from saathi.app import wiring

ROUTES = [(r"not starting|leaking", "service"), (r"warranty|amc", "general"), (r"^hello", "greeting")]
CHAT = [(r"treadmill is not starting", ("complaints_report", {"machine": "treadmill", "problem": "not starting"})),
        (r"purifier is leaking", ("complaints_report", {"machine": "water purifier", "problem": "leaking"})),
        (r"hall ac .*(warranty|amc)", ("cover_check", {"words": "hall ac"}))]


class Phone:
    """Stands in for a channel: keeps what each person was sent."""

    def __init__(self):
        self.got: dict[str, list[str]] = {}

    async def send(self, m, ref):
        from agentkit.messages import Receipt
        self.got.setdefault(m.to.split(":")[1], []).append(m.text)
        return Receipt("accepted", ref)


async def play(*lines: tuple[str, str]) -> dict[str, list[str]]:
    app, phone, ids = await wiring.build(chat=lambda: ScriptedChat(rules=CHAT), router=ScriptedRouter(ROUTES)), Phone(), count(1)
    for who, text in lines:
        await inbox.add(Inbound(f"m{next(ids)}", f"console:{who}", "text", text))
        while await inbox.run_one(app.handle):
            pass
        while await outbox.send_one({"console": phone}):
            pass
    return phone.got


async def saved(tenant: int) -> list[dict]:
    async with db.tx(tenant) as c:
        return await db.rows(c, "select * from complaint order by id")


def test_asks_which_checks_cover_and_tells_the_vendor_only_after_a_yes(gym, run):
    async def story():
        got = await play(("ravi", "treadmill is not starting"), ("ravi", "mooru"))
        assert not await saved(gym) and "fitworld" not in got
        ravi = got["ravi"]
        assert len(ravi) == 2 and "?" in ravi[0] and "door" in ravi[0] and "1." not in ravi[0]
        assert "Treadmill 3" in ravi[1] and "FitWorld" in ravi[1] and "warranty" in ravi[1] and "belt" in ravi[1]
        got = await play_on(got, ("ravi", "haudu"))
        [row] = await saved(gym)
        assert row["status"] == "told" and row["problem"] == "not starting"
        assert "Treadmill 3" in got["fitworld"][0] and "Pragati Gym" in got["fitworld"][0] and "day" in got["fitworld"][0]
        assert "FitWorld" in got["ravi"][-1] and any("Treadmill 3" in m for m in got["suresh"])

    async def play_on(before, *lines):
        from uuid import uuid4
        app, phone = await wiring.build(chat=lambda: ScriptedChat(rules=CHAT), router=ScriptedRouter(ROUTES)), Phone()
        phone.got = before
        for who, text in lines:
            await inbox.add(Inbound(uuid4().hex, f"console:{who}", "text", text))
            while await inbox.run_one(app.handle):
                pass
            while await outbox.send_one({"console": phone}):
                pass
        return phone.got
    run(story())


def test_no_saves_nothing(gym, run):
    async def story():
        got = await play(("ravi", "treadmill is not starting"), ("ravi", "near the door"), ("ravi", "beda"))
        assert not await saved(gym) and set(got) == {"ravi"}
    run(story())


def test_without_cover_it_is_saved_and_the_manager_is_told(gym, run):
    async def story():
        got = await play(("ravi", "the water purifier is leaking"), ("ravi", "yes"))
        [row] = await saved(gym)
        assert row["status"] == "open" and "Water purifier" in got["suresh"][0] and "fitworld" not in got
    run(story())


def test_a_question_in_the_middle_does_not_lose_the_draft(gym, run):
    async def story():
        got = await play(("ravi", "treadmill is not starting"), ("ravi", "is the hall ac under amc?"), ("ravi", "the third"), ("ravi", "yes"))
        assert any("CoolCare" in m for m in got["ravi"])
        assert [r["status"] for r in await saved(gym)] == ["told"]
    run(story())


def test_a_stranger_learns_nothing(gym, run):
    async def story():
        got = await play(("nobody", "treadmill is not starting"))
        assert len(got["nobody"]) == 1 and "Pragati" not in got["nobody"][0] and "manager" in got["nobody"][0]
    run(story())
