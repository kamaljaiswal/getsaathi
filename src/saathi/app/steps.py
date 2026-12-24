"""What Saathi does with a message, step by step. The order of the steps is in agentkit/graph.py."""
import logging
import time
from dataclasses import replace

from agentkit import drafts, graph, memory as kept
from agentkit.graph import Turn
from agentkit.identity import Caller
from agentkit.mcp import policy
from agentkit.messages import Inbound, Outbound
from agentkit.sarvam.router import best
from agentkit.storage import db, inbox, outbox
from saathi.app import words
from saathi.modules import assets, complaints, people, vendors

SURE = 0.7
MAYBE_DANGER = 0.3              # a warning too many is better than one too few
WARNING = "Please stop using it, switch it off if that is safe, and keep people away."
NOT_SAFE = "I cannot say that it is safe. Please stop using it and ask a technician to look at it."
FAILED = "I could not do this now, please try again."
UNCLEAR = "I did not understand. Please say it another way."
OFF_TOPIC = "I can only help with things that need repair, and their warranty or AMC."
NOT_DONE = "I have not saved or sent anything yet. Please tell me again what is wrong, and with which machine."
NOTHING = "Okay. I am not waiting for an answer from you. Tell me if something needs repair."
CHANGED = "Okay, I have changed it."
NEXT = "I will ask you about that one next. First:"
STALE = "That question is already closed."
STRANGER = "I don't know this number. Please ask your manager to add you."
VENDOR = "Thank you. I have noted that you replied."
ANSWERS = {                      # a draft is waiting: what is this message about?
    "correction": "Says the report above is wrong: not that machine or not that problem, but a different one instead. "
                  "For example: no, the other one; not this, that; nahi, woh wala; beda, adu alla.",
    "another": "The report above is right, and one more machine has a problem too: also, too, bhi, kooda. "
               "Or a new problem is told without saying that the report is wrong.",
    "other": "A question, a yes, thanks, or anything else."}
DANGER = {
    "danger": "Fire, smoke, burning smell, sparks, electric shock or current in the body of a machine, gas leak, explosion, "
              "somebody hurt, fallen or stuck in a machine.",
    "none": "Anything else: a machine that is broken, noisy, leaking water, not starting or not cooling, a loose or torn part, "
            "a question, an answer or a greeting."}
LANGUAGES = {"en": "English", "hi": "Hindi", "kn": "Kannada"}


class Conversation:
    """Answers one message at a time. It is also the Steps of the graph."""

    def __init__(self, registry, agents, router, memory):
        self.registry, self.agents, self.router, self.memory = registry, agents, router, memory
        self.labels = {name: a.manifest.wants for name, a in agents.items()} | {
            "greeting": "Only a greeting or thanks, such as hello, good morning, namaste, namaskara. Nothing is asked.",
            "off_topic": "Has nothing to do with machines, repairs, warranties or AMCs: news, sport, jokes, homework."}
        self.graph = graph.build(self, agents, memory)

    async def receive(self, m: Inbound) -> None:
        """What a channel calls. A danger is warned of here, not when the message's turn comes."""
        if await inbox.add(m) and m.kind == "text" and words.danger(m.text) and (me := await people.at(m.sender)):
            await self._warn(me, m)

    async def handle(self, m: Inbound) -> list[Outbound]:
        me = await people.at(m.sender)
        if me is None:
            known = await vendors.at(m.sender)
            return [Outbound(m.sender, VENDOR if known else STRANGER)]
        start, seen = time.perf_counter(), []
        policy.calls.set(seen)
        turn = Turn(replace(me, turn=m.id, said="" if m.kind == "tap" else m.text), m)
        thread = f"{me.tenant}:{me.id}"
        out = await graph.run(self.graph, thread, turn)
        await kept.prune(self.memory, thread)
        async with db.tx(me.tenant) as c:
            await db.log(c, me, "turn", intent=turn.label, score=turn.score, path=turn.path, tools=list(seen),
                         ms=round((time.perf_counter() - start) * 1000))
        return out

    # The steps

    async def guard(self, turn: Turn) -> bool:
        me, text = turn.me, turn.me.said
        if words.danger(text):
            await self._warn(me, turn.message)
            turn.told.append(WARNING)
            return False
        if words.asks_if_safe(text):
            say(turn, NOT_SAFE)
            return len(words.split(text)) <= 8           # a longer message also says what is wrong
        return False

    async def _warn(self, me: Caller, m: Inbound) -> None:
        """Goes ahead of all other messages. Once only, however often this runs."""
        source = f"{m.id}:danger"
        async with db.tx(me.tenant) as c:
            await c.execute("select pg_advisory_xact_lock(hashtext(%s))", (source,))
            if not await db.one(c, "select 1 as sent from outbound where source = %s limit 1", source):
                alarm = f"{me.name} wrote about a possible danger: \"{m.text[:300]}\". I asked them to stop using it and keep people away. Please check now."
                others = [x for x in await people.managers(c) if x.id != me.id]
                await outbox.put(c, me.tenant, source, [Outbound(me.address, WARNING), *(Outbound(x.address, alarm) for x in others)], urgent=True)

    async def load(self, turn: Turn) -> None:
        me = turn.me
        spoken = words.language(me.said)
        async with db.tx(me.tenant) as c:
            if spoken and spoken != me.language:
                await people.remember_language(c, me.id, spoken)
                turn.me = me = replace(me, language=spoken)
            await drafts.expire(c, me)
            turn.draft = await drafts.current(c, me)
            names = {a.id: a.name for a in await assets.everything(c)}
            turn.facts = [f"{names.get(x.asset, 'a machine')}: {x.problem} ({x.status})" for x in await complaints.recent(c, me, 5)
                          if x.status != "closed"]

    async def settle(self, turn: Turn) -> bool:
        me, m, draft = turn.me, turn.message, turn.draft
        if draft and draft.turn == m.id:
            return True                                  # made by this very message, which is being handled again
        if m.kind == "tap":
            verb, _, which = m.text.partition(":")
            which, _, version = which.partition(".")
            if not draft or which != str(draft.id) or verb not in ("yes", "no"):
                say(turn, STALE)
                return True
            if version != str(draft.version) or (verb == "yes" and draft.asks):
                turn.out.append(drafts.show(draft, me.address))      # the question has changed since that button
                turn.settled = True
                return True
            yes, no = verb == "yes", verb == "no"
        else:
            yes, no = words.is_yes(m.text), words.is_no(m.text)
        if not draft:
            return (yes or no) and await self._to_nothing(turn)
        if m.kind != "tap" and not yes and not no:
            await self._look(turn)                       # an answer may tell of a danger too
        async with db.tx(me.tenant) as c:
            if (yes or no) and m.kind != "tap" and not await outbox.had_seen(c, me.address, draft.about, m.id):
                turn.out.append(drafts.show(draft, me.address))      # their words were for an older question
                turn.settled = True
                return True
            if draft.asks and not (no and not draft.asks.no_is_answer):
                out = await drafts.answer(c, me, draft, m.text)
            elif no:
                out = await drafts.drop(c, me, draft)
            elif yes:
                out = await drafts.yes(c, me, draft)
            else:
                out = None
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
        questions = {"wants": self.labels, "danger": DANGER} | ({"answers": ANSWERS} if turn.draft else {})
        turn.likely = await self.router.decide(turn.message.text, questions)
        if turn.likely["danger"].get("danger", 0) >= MAYBE_DANGER and not turn.told:
            await self._warn(turn.me, turn.message)
            turn.told.append(WARNING)

    async def route(self, turn: Turn) -> str | None:
        text = turn.message.text
        if turn.message.kind == "tap" or not text.strip():
            return None
        await self._look(turn)
        turn.label, turn.score = best(turn.likely["wants"])
        if turn.draft and best(turn.likely["answers"])[0] == "correction":
            turn.corrects = True
            return "service"
        if turn.score < SURE or turn.label not in self.labels:
            return "general"
        if turn.label in self.agents:
            return turn.label
        if turn.told:
            return "service"                             # a danger is never small talk
        say(turn, self._greeting(turn) if turn.label == "greeting" else OFF_TOPIC)
        return None

    def _greeting(self, turn: Turn) -> str:
        hello = f"Hello {turn.me.name}."
        if turn.draft:
            return f"{hello} This is waiting for your answer:"
        if turn.facts:
            return f"{hello} Not closed yet: {'; '.join(turn.facts)}."
        return f"{hello} Tell me what needs repair, or ask about a warranty or an AMC."

    def header(self, turn: Turn, focus: str) -> str:
        me = turn.me
        how = "" if me.language == "en" or words.in_own_letters(me.said) else ", written in English letters"
        parts = [f"Reply in {LANGUAGES.get(me.language, me.language)}{how}.", f"You are talking with {me.name} ({me.role})."]
        if focus:
            parts.append(f"The talk was last about: {focus}.")
        if turn.draft:
            parts.append(f"A report is waiting for their answer: \"{turn.draft.asks.question if turn.draft.asks else turn.draft.summary}\"")
            if turn.corrects:
                parts.append("Now they say that it is wrong. Start the report again as it should be.")
        if turn.facts:
            parts.append(f"Open complaints, as information only: {'; '.join(turn.facts)}.")
        return " ".join(" ".join(parts).split())

    async def reply(self, turn: Turn) -> None:
        me = turn.me
        async with db.tx(me.tenant) as c:
            changed = turn.corrects and turn.draft and await drafts.replace_with_new(c, me, turn.draft)
            draft = await drafts.current(c, me)
            later = turn.draft and not changed and await drafts.waits(c, me)
        if changed:
            say(turn, CHANGED)
        elif later:
            say(turn, NEXT)
        if turn.failed:
            say(turn, FAILED)
        elif turn.answer and turn.answer.text:
            text = turn.answer.text
            looked_up = any(call["tool"] == "complaints_mine" for call in policy.calls.get() or [])
            if words.calls_it_safe(text):
                if not any(o.text == NOT_SAFE for o in turn.out):
                    say(turn, NOT_SAFE)
            elif words.claims_done(text, looked_up):
                if not draft:                            # with a draft, its own question tells the truth
                    say(turn, NOT_DONE)
            else:
                turn.out.append(Outbound(me.address, text, english=False))
        if draft:
            turn.out.append(drafts.show(draft, me.address))
        if not turn.out and not turn.told:
            say(turn, UNCLEAR)


def say(turn: Turn, text: str) -> None:
    turn.out.append(Outbound(turn.me.address, text))
