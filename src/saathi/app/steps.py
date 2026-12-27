"""What Saathi does with a message, step by step. The order of the steps is in agentkit/graph.py."""
import logging
import time
from dataclasses import replace

from agentkit import drafts, graph, memory as kept
from agentkit.graph import Turn
from agentkit.identity import Caller
from agentkit.mcp import policy
from agentkit.messages import Inbound, Outbound
from agentkit.sarvam.documents import Reader
from agentkit.sarvam.router import best
from agentkit.sarvam.speech import Saaras
from agentkit.storage import db, inbox, outbox
from saathi.app import answers, correcting, header, hearing, manner, morning, numbers, papers, places, replies, vendor, words
from saathi.app.phrases import (CHANGED, FAILED, MORE, NEXT, NOT_CLOSED, NOT_DONE, NOT_HEARD, NOT_SAFE, NOTHING, OFF_TOPIC, PARTLY, RESEND,  # noqa: F401
                                STRANGER, UNCLEAR, WARNING)
from saathi.app.questions import ANSWERS, DANGER, DETAILS, NONE, fits, named
from saathi.modules import assets, complaints, guidance, people, vendors

SURE = 0.7                       # to answer without an agent
ASIDE = 0.9                      # the same while a question is open: what they wrote may well be its answer
LIKELY = 0.55                    # to choose an agent: it can still pass it on
MAYBE_DANGER = 0.3              # a warning too many is better than one too few
AFTER_REPAIR = 0.6              # they tell the price we asked for: "500, a loose wire" is what was mended


class Conversation:
    """Answers one message at a time. It is also the Steps of the graph."""

    def __init__(self, registry, agents, router, memory):
        self.registry, self.agents, self.router, self.memory = registry, agents, router, memory
        self.unsure, self.urgent = (next(n for n, a in agents.items() if what in a.manifest.takes) for what in ("unsure", "danger"))
        self.reader, self.ear, self.channels = Reader(), Saaras(), {}      # who reads photos, who hears voice notes, where they come from
        self.labels = {name: a.manifest.wants for name, a in agents.items()} | {
            "greeting": "Only a greeting or thanks, such as hello, good morning, namaste, namaskara. Nothing is asked.",
            "off_topic": "Has nothing to do with this place or its work: news, sport, jokes, recipes, homework."}
        self.graph = graph.build(self, agents, memory)

    async def receive(self, m: Inbound) -> None:
        """What a channel calls. A danger is warned of here, not when the message's turn comes."""
        if await inbox.add(m) and m.kind in ("text", "photo") and words.danger(m.text) and (me := await people.at(m.sender)):
            await self.warn(me, m)

    async def handle(self, m: Inbound) -> list[Outbound]:
        me = await people.at(m.sender)
        known = [] if me else await vendors.at(m.sender)
        hearing.shows_work(self.channels, m, me or known)
        if m.kind == "voice" and (me or known):              # a stranger's voice is never sent anywhere
            m = await hearing.as_words(self.ear, self.channels, m) or m
            if m.kind == "voice":
                return [Outbound(m.sender, NOT_HEARD)]
        if me is None:
            return await vendor.answer(self.router, m, known) if known else [Outbound(m.sender, STRANGER)]
        start, seen = time.perf_counter(), []
        policy.calls.set(seen)
        turn = Turn(replace(me, turn=m.id, said="" if m.kind == "tap" else m.text), m)
        thread = f"{me.tenant}:{me.id}"
        out = await graph.run(self.graph, thread, turn)
        await kept.prune(self.memory, thread)
        async with db.tx(me.tenant) as c:
            await db.log(c, me, "turn", intent=turn.label, score=turn.score, path=turn.path, message=m.id, tools=list(seen),
                         **{k: v for k, v in (("failed", turn.failed), ("blocked", turn.blocked)) if v},
                         ms=round((time.perf_counter() - start) * 1000))
        return out + await morning.while_here(turn.me)

    # The steps

    async def guard(self, turn: Turn) -> bool:
        me, text = turn.me, turn.me.said
        if words.danger(text):
            await self.warn(me, turn.message)
            turn.told.append(WARNING)
            return False
        if words.asks_if_safe(text):
            say(turn, NOT_SAFE)
            return len(words.split(text)) <= 8           # a longer message also says what is wrong
        return False

    async def warn(self, me: Caller, m: Inbound) -> None:
        """Goes ahead of all other messages. Once only, however often this runs."""
        source = f"{m.id}:danger"
        async with db.tx(me.tenant) as c:
            await c.execute("select pg_advisory_xact_lock(hashtext(%s))", (source,))
            if not await db.one(c, "select 1 as sent from outbound where source = %s limit 1", source):
                await hearing.language(c, me, m.text, m.heard)
                alarm = f"{me.name} wrote about a possible danger: \"{m.text[:300]}\". I asked them to stop using it and keep people away. Please check now."
                others = [x for x in await people.managers(c) if x.id != me.id]
                await outbox.put(c, me.tenant, source, [Outbound(me.address, WARNING), *(Outbound(x.address, alarm) for x in others)], urgent=True)

    async def load(self, turn: Turn) -> None:
        async with db.tx(turn.me.tenant) as c:
            turn.me = me = await manner.known(c, await hearing.language(c, turn.me, turn.me.said, turn.message.heard))
            await drafts.expire(c, me)
            turn.draft = await drafts.current(c, me)
            turn.news = await outbox.from_others(c, me.tenant, me.address, await people.changed_at(c, me.id))
            names = {a.id: a.name for a in await assets.everything(c, retired=True)}
            turn.named = named(me.said, {*names.values(), *(v.name for v in await vendors.everyone(c))})
            turn.ready = fits(await guidance.answers(c), turn.named)
            turn.facts = [f"{names.get(x.asset, 'one thing')}: {x.problem} ({x.status})" for x in await complaints.recent(c, me, 5)
                          if x.status not in ("closed", "cancelled")]

    async def settle(self, turn: Turn) -> bool:
        me, m, draft = turn.me, turn.message, turn.draft
        if draft and draft.turn == m.id:
            return True                                  # made by this very message, which is being handled again
        if m.kind in ("photo", "document"):
            return False
        if (told := await numbers.told(turn)) is not None:
            if told:
                say(turn, told)
            return True
        yes, no = answers.plain(m)
        if not draft and m.kind != "tap":
            if yes or no:
                return await self._to_nothing(turn)
            if there := await places.known(turn):
                say(turn, there)
            return bool(there)
        if m.kind != "tap" and not yes and not no:
            await self._look(turn)                       # an answer may tell of a danger too
            if self._written(turn):
                return False                             # they ask something else: it is not the answer we wait for
        async with db.tx(me.tenant) as c:
            out = await answers.settle(c, me, m, draft)
            if out is None:
                return False
            await outbox.put(c, me.tenant, m.id, out)    # with the change itself: both, or neither
        turn.told += [o.text for o in out if o.to == me.address]
        turn.settled = True
        return True

    async def _to_nothing(self, turn: Turn) -> bool:
        """A yes or a no, and no draft. If an agent asked something, the agent reads it. Else it answers nothing."""
        async with db.tx(turn.me.tenant) as c:
            if await outbox.asked(c, turn.me.address):
                return False
        say(turn, NOTHING)
        return True

    async def _look(self, turn: Turn) -> None:
        """One call to the router for all we want to know. It also sees dangers that the word list does not know."""
        if turn.likely or not turn.message.text.strip():
            return
        questions = {"wants": self.labels, "danger": DANGER} | ({"answers": ANSWERS | (DETAILS if self._grows(turn) else {})} if turn.draft else {})
        if turn.ready:
            questions["ready"] = {str(a.id): a.question for a in turn.ready} | {"none": NONE}
        turn.likely = await self.router.decide(turn.message.text, questions)
        paid = turn.draft and turn.draft.action == "complaints.close" and complaints.price(turn.message.text)
        if turn.likely["danger"].get("danger", 0) >= (AFTER_REPAIR if paid else MAYBE_DANGER) and not turn.told:
            await self.warn(turn.me, turn.message)
            turn.told.append(WARNING)

    async def route(self, turn: Turn) -> str | None:
        text = turn.message.text
        if turn.message.kind in ("photo", "document"):
            return await self._photo(turn)
        if turn.message.kind == "tap" or not text.strip():
            return None
        await self._look(turn)
        turn.label, turn.score = best(turn.likely["wants"])
        if written := self._written(turn):
            say(turn, written)                           # the admin's own words, and no model's
            turn.written = written
            return None
        about = await correcting.about(turn) if turn.draft else ""
        if about == "unclear":
            return None
        if about in ("correction", "details"):
            turn.corrects = about == "correction"
            return self._owner(turn.draft)
        if turn.score < (LIKELY if turn.label in self.agents else SURE) or turn.label not in self.labels or turn.label == "off_topic" and turn.named:
            return self.unsure
        if turn.label in self.agents:
            return turn.label
        if turn.told:
            return self.urgent                           # a danger is never small talk
        say(turn, self._greeting(turn) if turn.label == "greeting" else OFF_TOPIC)
        return None

    def _written(self, turn: Turn) -> str | None:
        """The admin's answer to what this message asks, unless an agent has work to do with it or a danger was told of."""
        ready, sure = best(turn.likely.get("ready", {}))
        busy = turn.told or best(turn.likely.get("wants", {}))[0] in set(self.agents) - {self.unsure}
        if busy or ready == "none" or sure < (ASIDE if turn.draft else SURE):
            return None
        return next((a.answer for a in turn.ready if str(a.id) == ready), None)

    async def _photo(self, turn: Turn) -> str | None:
        """A fault that the words under it tell of goes to its agent. Else we read what is on it."""
        await self._look(turn)
        if turn.likely and best(turn.likely["wants"])[0] == self.urgent and turn.likely["wants"][self.urgent] >= LIKELY:
            return self.urgent
        for text in await papers.take(self.reader, self.channels, turn.me, turn.message):
            say(turn, text)
        return None

    @staticmethod
    def _grows(turn: Turn) -> bool:
        """May details of the open draft come in any order, through its agent?"""
        return getattr(drafts.ACTIONS.get(turn.draft.action), "grows", False)

    def _owner(self, draft: drafts.Draft) -> str:
        """The agent whose tools start drafts of this kind, from its file."""
        module, tool = draft.action.split(".")[0], draft.action.replace(".", "_")
        much = {n: sum(t.startswith(f"{module}_") for t in a.manifest.tools) for n, a in self.agents.items()}
        best_at = max(much, key=much.get) if any(much.values()) else self.urgent     # the one with most of its module's tools
        return next((n for n, a in self.agents.items() if tool in a.manifest.tools), best_at)

    def _greeting(self, turn: Turn) -> str:
        hello = f"Hello {turn.me.name}."
        if turn.draft:
            return f"{hello} This is waiting for your answer:"
        if turn.facts:
            return f"{hello} Not closed yet: {'; '.join(turn.facts)}."
        return f"{hello} Tell me what needs repair, or ask about a warranty or an AMC.{manner.example(turn.me.manner)}"

    def header(self, turn: Turn, focus: str) -> str:
        return header.write(turn, focus, bool(turn.draft) and self._grows(turn))

    async def reply(self, turn: Turn) -> None:
        me = turn.me
        async with db.tx(me.tenant) as c:
            changed = turn.corrects and turn.draft and (await drafts.replace_with_new(c, me, turn.draft) or await correcting.by_itself(c, turn))
            draft = await drafts.current(c, me)
            waits = await drafts.waits(c, me)            # this message began one that is not asked about yet
            later = turn.draft and not changed and waits
            nothing = await drafts.reasons(c, me)
        if changed and not nothing:
            say(turn, CHANGED)
        replies.from_agents(turn, draft)
        for why in nothing:
            if all(o.text != why for o in turn.out):
                say(turn, why)
        if turn.failed:                                  # if this message got as far as a draft, say that, not that all failed
            begun = turn.out or changed or later or draft and draft.turn == turn.message.id      # or a part was answered
            say(turn, PARTLY if begun else RESEND if draft else FAILED)
        if draft and (later or not replies.already_asked(turn, draft)):     # "First:" needs its question
            if later or waits and turn.message.kind == "text":       # one paper on a photo may begin two: that is no news to them
                say(turn, NEXT if later else MORE)
            replies.ask_again(turn, drafts.show(draft, me.address))
        if not turn.out and not turn.told:
            say(turn, UNCLEAR)


def say(turn: Turn, text: str) -> None:
    turn.out.append(Outbound(turn.me.address, text))
