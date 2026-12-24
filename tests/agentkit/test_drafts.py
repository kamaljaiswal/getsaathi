"""Drafts, with a small made-up action: it needs a colour, and its summary shows a price that can change."""
import asyncio
from dataclasses import replace

import pytest

from agentkit import drafts
from agentkit.messages import Outbound
from agentkit.module import Ask, Module, Ready
from agentkit.storage import db
from saathi.modules import people


class Paint:
    name, roles = "test.paint", ("staff",)

    def __init__(self):
        self.price, self.applied, self.prepared = 5, [], []

    async def prepare(self, c, me, data):
        self.prepared.append(data["what"])
        if "colour" not in data:
            return Ask("colour", f"Which colour for the {data['what']}?")
        return Ready(f"Paint the {data['what']} {data['colour']} for {self.price}?", data)

    async def read(self, c, me, data, field, text):
        return {**data, field: text} if text in ("red", "blue") else None

    async def apply(self, c, me, data):
        self.applied.append(data["what"])
        return [Outbound(me.address, f"Painted the {data['what']}.")]


@pytest.fixture
def paint():
    action, before = Paint(), dict(drafts.ACTIONS)
    drafts.register([Module("test", "", actions=(action,))])
    yield action
    drafts.ACTIONS.clear()
    drafts.ACTIONS.update(before)


async def ravi(turn: str = "m1"):
    return replace(await people.at("console:ravi"), turn=turn)


async def state(gym: int) -> list[str]:
    async with db.tx(gym) as c:
        return [r["state"] for r in await db.rows(c, "select state from draft order by id")]


def test_question_answer_summary_yes(gym, run, paint):
    async def work():
        me = await ravi()
        async with db.tx(gym) as c:
            await drafts.start(c, me, "test.paint", {"what": "door"})
            d = await drafts.current(c, me)
            shown = drafts.show(d, me.address)
            assert (d.turn, d.summary, d.data["turn"]) == ("m1", None, "m1")
            assert shown == Outbound(me.address, "Which colour for the door?", about={"draft": d.id, "version": 1})
            assert await drafts.answer(c, me, d, "how much is it?") is None
            [summary] = await drafts.answer(c, me, d, "red")
            assert summary.text == "Paint the door red for 5?"
            assert [b.id for b in summary.buttons] == [f"yes:{d.id}.2", f"no:{d.id}.2"]
            d = await drafts.current(c, me)
            assert d.turn == "m1" and await drafts.answer(c, me, d, "blue") is None and not paint.applied
        async with db.tx(gym) as c:
            assert [o.text for o in await drafts.yes(c, me, d)] == ["Painted the door."]
            assert await drafts.current(c, me) is None
        assert paint.applied == ["door"] and await state(gym) == ["saved"]
    run(work())


def test_others_wait_and_open_one_by_one(gym, run, paint):
    async def work():
        me = await ravi()
        async with db.tx(gym) as c:
            for what in ("door", "wall", "gate"):
                await drafts.start(c, me, "test.paint", {"what": what, "colour": "red"})
            assert paint.prepared == ["door"]            # the rest are looked at when they open
        assert await state(gym) == ["open", "queued", "queued"]
        async with db.tx(gym) as c:
            out = await drafts.yes(c, me, await drafts.current(c, me))
            assert [o.text for o in out] == ["Painted the door.", "Paint the wall red for 5?"]
            out = await drafts.drop(c, me, await drafts.current(c, me))
            assert [o.text for o in out] == ["Okay, I have not done anything.", "Paint the gate red for 5?"]
        assert await state(gym) == ["saved", "dropped", "open"] and paint.applied == ["door"]
    run(work())


def test_changed_meanwhile_is_shown_again_and_not_saved(gym, run, paint):
    async def work():
        me = await ravi()
        async with db.tx(gym) as c:
            await drafts.start(c, me, "test.paint", {"what": "door", "colour": "red"})
            d = await drafts.current(c, me)
            paint.price = 9
            assert [o.text for o in await drafts.yes(c, me, d)] == ["Paint the door red for 9?"] and not paint.applied
            assert [o.text for o in await drafts.yes(c, me, d)] == ["Paint the door red for 9?"]     # the old question again
            assert [o.text for o in await drafts.yes(c, me, await drafts.current(c, me))] == ["Painted the door."]
    run(work())


def test_a_double_yes_saves_once(gym, run, paint):
    async def work():
        me = await ravi()
        async with db.tx(gym) as c:
            await drafts.start(c, me, "test.paint", {"what": "door", "colour": "red"})
            d = await drafts.current(c, me)

        async def tap():
            async with db.tx(gym) as c:
                return [o.text for o in await drafts.yes(c, me, d)]
        assert sorted(await asyncio.gather(tap(), tap())) == [["Painted the door."], ["That is already done."]]
        async with db.tx(gym) as c:                      # a late no must not claim that nothing was done
            assert [o.text for o in await drafts.drop(c, me, d)] == ["That is already done."]
        assert paint.applied == ["door"]
    run(work())


def test_only_its_owner_and_only_with_the_right_role(gym, run, paint):
    async def work():
        me, boss = await ravi(), await people.at("console:suresh")
        async with db.tx(gym) as c:
            await drafts.start(c, me, "test.paint", {"what": "door", "colour": "red"})
            await drafts.start(c, boss, "test.paint", {"what": "wall", "colour": "red"})
            await drafts.yes(c, boss, await drafts.current(c, me))
            [refusal] = await drafts.yes(c, boss, await drafts.current(c, boss))
            assert "staff" in refusal.text and not paint.applied
    run(work())


def test_a_failed_save_leaves_the_draft_open(gym, run, paint):
    async def work():
        me = await ravi()
        async with db.tx(gym) as c:
            await drafts.start(c, me, "test.paint", {"what": "door", "colour": "red"})

        async def fail(c, me, data):
            raise ValueError("no")
        paint.apply = fail
        with pytest.raises(ValueError):
            async with db.tx(gym) as c:
                await drafts.yes(c, me, await drafts.current(c, me))
        assert await state(gym) == ["open"]
    run(work())


def test_a_day_later_it_is_dropped_and_the_next_opens(gym, run, paint):
    async def work():
        me = await ravi()
        async with db.tx(gym) as c:
            await drafts.start(c, me, "test.paint", {"what": "door"})
            await drafts.start(c, me, "test.paint", {"what": "wall"})
            await c.execute("update draft set created_at = now() - interval '25 hours' where state = 'open'")
            await drafts.expire(c, me)
            assert (await drafts.current(c, me)).data["what"] == "wall"
        assert await state(gym) == ["dropped", "open"]
    run(work())


@pytest.mark.parametrize("text", ["is the hall ac under amc?", "is the hall ac under amc", "what is T3", "when will they come",
                                  "hall ac amc ideya", "warranty kab tak hai", "do we have amc", "ಯಾವಾಗ ಬರುತ್ತಾರೆ"])
def test_a_question_of_their_own(text):
    assert drafts.asking(text)


@pytest.mark.parametrize("text", ["is leaking", "does not start", "when I press start it beeps", "do", "do number", "ಮೂರು", "the third one"])
def test_not_a_question(text):
    assert not drafts.asking(text)
