# The contract between the parts

Real types are in `src/agentkit/messages.py`, `identity.py`, `module.py` and the `schema/*.sql` files. This page names the functions each part offers. Nobody changes it alone: ask the lead.

## Rules
1. `agentkit` never imports `saathi`. A module uses another only through its `__init__.py`, and only if it is in `needs`.
2. `c` is an open connection inside a transaction. Whoever opens it (`async with tx(tenant) as c`) owns it; functions that take `c` never commit.
3. Every function with SQL is `async`. `rules.py` is plain Python: no SQL, no AI, no clock (today is passed in).
4. No file over 250 lines. No name of an industry or of a kind of machine in `src/`; examples in docstrings use "the hall one", "T3".
5. Text for people: English, short, like a person. One question at a time. Never numbered choices.
6. `me.manner.thing` is what one thing is called in this place. A sentence for people uses it, or avoids the word ("Which one is it?"). It never says "machine" by itself. `me.manner` is loaded in the chat only, so tools may use it; a draft or a message to a vendor may not.
7. Only the lead writes: this page, the three type files, `module/__init__.py`, `schema/`, `settings.py`, `wiring.py`, `sample.py`, `tests/conftest.py`, `tests/test_story.py`, `tests/test_architecture.py`.

## agentkit/storage (Backend)
```python
# db.py
def configure(url: str, fixed_today: date | None = None) -> None
async def open_pool() -> None;  async def close_pool() -> None
def tx(tenant: int | None = None)          # async context manager -> connection; rows are dicts; sets app.tenant
async def one(c, sql, *args) -> dict | None;  async def rows(c, sql, *args) -> list[dict]
async def today(c) -> date                 # in the tenant's time zone, or fixed_today
async def now(c) -> datetime               # the clock there; midnight on a fixed day
async def log(c, me: Caller | None, kind: str, **detail) -> None     # activity; never what people wrote
# schema.py (sync, as the owner)
def apply(owner_url: str, app_password: str, modules: Iterable[Module]) -> None   # role, kit files, then modules in_order; each file once
# inbox.py
async def add(m: Inbound) -> bool          # False if seen before
async def idle() -> bool                      # nothing is waiting or being handled
async def run_one(handle: Callable[[Inbound], Awaitable[list[Outbound]]]) -> bool   # one message per sender at a time, in order
# outbox.py
async def put(c, tenant: int | None, source: str, messages: list[Outbound]) -> None      # numbers follow what `source` already has
async def last_about(c, to: str) -> dict
async def send_one(channels: dict[str, Channel]) -> bool        # Channel is in agentkit/channels/base.py; key is the address prefix
```
`run_one`: hold the row, call `handle(m)`, then in one transaction put the replies and mark it done. If replies with this source exist already and it is not marked done, only mark it. Three failures: reply "I could not do this. Please send it again." and mark it done.

## agentkit/drafts.py (Backend)
```python
def register(modules) -> None                               # fills ACTIONS: dict[str, Action]
async def start(c, whom: Caller, action: str, data: dict, nth: int = 0) -> str | None   # open, or queued if one is open. Keeps whom.turn as data["turn"]
async def current(c, whom: Caller) -> Draft | None          # Draft(id, action, data, asks: Ask | None, summary: str | None, turn: str)
def show(draft: Draft, to: str) -> Outbound                 # its question, or its summary with Yes and No buttons; about={"draft": id}
async def answer(c, me, draft: Draft, text: str) -> list[Outbound] | None   # action.read, then prepare, then show. None: not an answer
async def yes(c, me, draft: Draft) -> list[Outbound]        # lock, prepare again; changed summary: show that. Else apply, mark saved
async def drop(c, me, draft: Draft) -> list[Outbound]       # "Okay, I have not done anything." and the next queued one, if any
async def expire(c, me) -> list[Outbound]                             # drops those older than a day
```
`yes` and `drop` open the next queued draft and add its `show`. A role not in `action.roles` cannot say yes. `prepare` is called for the next draft when it opens, not when it is queued.

## agentkit/mcp (MCP)
```python
# server.py
def build(modules, desks: dict[str, str]) -> FastMCP    # desks: each agent's name and what it is for; mounts module.tools as "<module>_<tool>", adds skills as skill://<name>/SKILL.md, and desk_pass_on
def aside(text) -> str              # JSON {"aside": text}: a hint for the model only, never a look-up to tell of
DONE: str                           # JSON {"ended": true}: what a draft-making tool returns
# policy.py: a middleware. Caller known, tool in caller.tools, role in meta["roles"], else ToolError("Not available.")
# calls: ContextVar[list | None]    # when set, gets {"tool": name, "ms": int} for each call. Never the inputs
```
`desk_pass_on(to: str)` returns JSON `{"ended": true, "pass_to": to}`. A tool: `@router.tool(meta={"roles": ["staff", "manager"], "kind": "read"})`, with `me: Caller = Depends(caller)` (from `fastmcp.dependencies`). `"topic": False` in the meta: its inputs never become what the talk is about.

## Modules (Backend writes rules, queries, actions; MCP writes tools and skills)
```python
# people
async def at(address: str) -> Caller | None                 # opens its own transaction
async def get(c, id: int) -> Caller;   async def managers(c) -> list[Caller]
async def remember_language(c, id: int, language: str) -> None
# vendors
async def at(address: str) -> list[Caller]                  # role "vendor"; one address may serve several tenants
async def get(c, id: int) -> Vendor                         # Vendor(id, name, address, language, messages_ok: bool, calls_ok: bool)
# assets
Asset(id, tag, name, place, also_called: tuple[str, ...], model)
async def everything(c) -> list[Asset];  async def get(c, id: int) -> Asset
def find(words: str, assets: list[Asset], said: str = "") -> list[Asset]   # [] none, [one] sure, several: ask
def pick(text: str, options: list[Asset]) -> Asset | None   # an answer to "which one?": "mooru", "third", "near the door", "T3"
def which(options: list[Asset]) -> str                      # "Which one: Treadmill 1 (T1, RunWell R7) by the window, Treadmill 2 (T2, RunWell R7) or ...?"
# cover
Decision(answer: "covered" | "unsure" | "choose" | "none", contract: Contract | None, vendor: Vendor | None, options: tuple[Vendor, ...])
Contract(id, asset, vendor, kind, starts, ends, parts: dict, covers_rest: bool | None, exclusions: str | None)
async def decide(c, asset: int, part: str | None) -> Decision
def phrase(d: Decision, part: str | None) -> str            # "It is under FitWorld's warranty until 30 June 2027, except the belt."
async def ending(c, within: int) -> list[Contract]
# complaints
Complaint(id, asset, problem, part, raised_by, also, vendor, contract, covered, status, visit_day, amount, created_at, told_at, closed_at)
async def open_on(c, asset: int) -> list[Complaint];  async def recent(c, me: Caller, n: int = 10) -> list[Complaint]
```
`find(..., said=)`: the model may add a word the person never used, so a match counts as sure only if the person's own words fit that asset better than any other.

**Tools:** `assets_card(words)`; `cover_check(words, part="")`; `cover_due(days=30)`; `complaints_mine()`; `upkeep_due(words="", days=30)`; `complaints_report(machine, problem="", part="")`. Reads return short facts as text. `complaints_report` calls `drafts.start(c, me, "complaints.report", {"words", "problem", "part", "said"})` and returns `DONE`. `assets_register(name="", place="")` and `cover_record(thing="", kind="", vendor="", until="", since="", left_out="")` work the same way with `assets.register` and `cover.record`; called again, they add to the draft that is open. Code, not the model, works out the dates and the tag.

**Skills.** A module brings the know-how for its own tools as `skills/<name>/SKILL.md`; an agent's file names the skills it reads. They are read whole when the app starts.

| Module | Skill | Tells when to call, and how to answer from |
|---|---|---|
| complaints | report-fault | complaints_report |
| assets, cover | keep-records (in cover) | assets_register, cover_record |
| cover | look-up-cover | cover_check, cover_due, cover_vendors |
| stats | count-and-compare | stats_assets, stats_repairs, stats_life |
| guidance | find-guidance | guidance_search |
| retire | retire-a-thing | retire_thing |

A skill names only tools of its own module, except where the answer needs two. What belongs to no module stays in the agent's file: who it is, handing over, and what is true of every answer. One rule stands in one place only. Danger, asking for a yes, and roles are code, never a skill.

**`complaints.report`** asks, in order: which machine (none found, or several); what is wrong, if empty or vague ("problem", "kharab"); if it is already reported and open, "Ravi already reported this. Shall I add you to it?". Its summary for a covered or unsure machine whose vendor agreed to messages: "Treadmill 3: not starting. It is near the door. It is under FitWorld's warranty until 30 June 2027, except the belt. Shall I tell FitWorld?" The place is there to show a wrong match, and the tag too when another of its kind stands in the same place. No cover: "Hall fan: not working. I found no warranty or AMC for it. Shall I note this fault and tell Suresh?" Vendor has not agreed: note it, and say to call them.
On yes: the row; the vendor's message with place, machine and problem and the question "Which day can you come?"; "Done. I have told FitWorld." to the reporter; a line to each other manager.

## agentkit agents and sarvam (Agents)
```python
# sarvam/chat.py
def model(name="") -> BaseChatModel                         # "sarvam-105b:none": a Token Factory model, and how hard it thinks; reads SARVAM_API_KEY itself
# sarvam/router.py
class Router(Protocol): async def decide(self, text: str, questions: dict[str, dict[str, str]]) -> dict[str, dict[str, float]]
class Decisions: ...                                        # Sarvam Prism, then Clef; if both fail, no answers
# sarvam/scripted.py
class ScriptedRouter; class ScriptedChat(BaseChatModel)     # rules given by the test: regex -> label, regex -> tool call or words
# agent.py
Manifest.load(path) ; Agent(manifest, registry, model) ; await agent.check() ; await agent.answer(me, messages) -> Answer(text, ended, pass_to, focus, tools)      # pass_to: all the desks it handed a part to; each is asked in turn
# memory.py
def setup(owner_url: str) -> None;  def saver(app_url: str)   # async context manager -> AsyncPostgresSaver
# graph.py
def build(steps: Steps, agents: dict[str, Agent], memory) -> compiled graph      # Steps is a Protocol implemented by app/steps.py
```
Kept between messages: the last things said, what the talk is about (for an hour), and whose talk it is. With another role or number the talk starts afresh.

## Channels
```python
# agentkit/channels/base.py   Channel: async def send(message, ref) -> Receipt
# console.py, web.py (Web; mark, talk: what a page shows), whatsapp.py (WhatsApp; verified, parse, receipts)
# outbox.became(receipt, lost): later news about a sent message
```
A new channel is one file with `send`, one line in `app/main.py`, and whatever brings its messages to `Conversation.receive`.

## app (Agents: steps.py, words.py, agents/*.yaml. Frontend: main.py, chat.py)
```python
# steps.py
class Conversation:
    def __init__(self, registry, agents, router, memory)
    async def handle(self, m: Inbound) -> list[Outbound]    # person: the graph. vendor: app/vendor.py. nobody: the refusal
# wiring.py (lead)
async def build(chat=None, router=None, memory=None) -> Conversation
def prepare(); running(channels, chat=None, router=None)      # async context manager: the workers
# settings.py (lead)   settings() -> Settings
# sample.py (lead)     load(owner_url, path, prefix="console", visitor=None, today=None, hours=None, real=None, history=False) -> int   # the tenant's id
# manner.py            how we speak in one kind of place. header.py: what an agent is told about one message
```
