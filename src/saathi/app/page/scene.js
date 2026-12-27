"use strict";
// What happens at the place. A visitor picks a situation; then the phones themselves are the control.
// A situation is in the place's own sample file. Nothing is counted: what comes next is read from the chats.
const PATIENCE = 12000;    // ms: longer than this we do not wait for a reply
let scene = 0, lastMove = "", callDone = false, onExample = false, dawn = 0;
let alone = false;         // the visitor closed the suggestions, to write or speak in their own words
let calls = [];            // each call in this situation: who rang, and the last message before it
const kept = () => JSON.parse(sessionStorage.getItem("scenes") || "{}");
const from = () => kept()[scene];
const keep = (all) => sessionStorage.setItem("scenes", JSON.stringify(all));
const sceneNow = () => place.scenes[scene];

// From here on, messages belong to this situation.
function beginScene() {
  const talk = state ? state.talk : [];
  keep({ ...kept(), [scene]: { at: talk.length ? talk[talk.length - 1].at : "", tags: state ? state.board.things.map((t) => t.tag) : null } });
}

function pickScene(i) {
  hangUp(); stopNote(false);
  scene = i; lastMove = ""; callDone = onExample = false; dawn = 0; calls = []; alone = false;
  if (state && (!from() || whatNow().over)) beginScene();
  showSides();
  draw();
  lookReport();
}

const rang = (key) => { const talk = state ? state.talk : []; calls.push({ key, at: talk.length ? talk[talk.length - 1].at : "" }); };
const since = () => { const b = from(); return state && b ? state.talk.filter((m) => m.at > b.at) : []; };
const question = (key) => { const last = state && state.talk.filter((m) => m.who === key).pop(); return last && !last.mine && (last.buttons || []).length ? last : null; };

// A reply is still on its way: somebody wrote just now. A paper gets two: that it is being read, and what it says.
function unanswered(talk) {
  if (dawn && Date.now() - dawn < PATIENCE && !talk.some((m) => !m.mine)) return true;
  return [...new Set(talk.map((m) => m.who))].some((who) => {
    const theirs = talk.filter((m) => m.who === who), at = theirs.findLastIndex((m) => m.mine), last = theirs[at];
    return at >= 0 && theirs.length - at - 1 < (last.photo ? 2 : 1) && Date.now() - Date.parse(last.at) < PATIENCE * (last.photo ? 5 : 1);
  });
}

function whatNow() {
  if (isReport()) return reportNow(sceneNow());
  const s = sceneNow(), talk = since(), name = (key) => place.people.find((p) => p.key === key).name;
  let at = "";
  const next = s.moves.find((move) => {                 // the first one that nobody has done yet
    if (move.call) return !callDone;
    const did = move.morning ? talk.find((m) => !m.mine && m.who === move.who)
      : talk.find((m) => m.mine && m.who === move.who && m.at > at && (move.photo ? m.photo : !isTap(m, state.talk)));
    if (did) at = did.at;
    return !did;
  });
  if (busy || talk.some((m) => m.waiting) || unanswered(talk)) return { tell: "Asset Saathi is working on it.", working: true };
  if (live || onExample) return { tell: next ? next.tell : "" };
  const asked = [s.left, s.right].find((key) => key && talk.length && question(key) && talk.includes(question(key)));
  if (asked) return { tell: `Asset Saathi asks before it does anything. Answer for ${name(asked)}.`, asked };
  const taps = talk.filter((m) => isTap(m, state.talk)), refused = taps.length && !isYes(taps[taps.length - 1]);
  if (refused && (!next || next.who === s.right)) return { tell: "With a no, nothing is saved or sent. Write again in your own words, or pick another situation." };
  if (!next && !s.right && !s.thing && !newThing()) return { tell: `It is not saved yet. Go on in ${name(s.left)}’s chat.` };
  if (!next) return { tell: s.end, over: true };
  if (next.who === s.right && !talk.some((m) => !m.mine && m.who === s.right)) return { tell: `Nothing has gone to ${name(s.right)} yet. Go on in ${name(s.left)}’s chat.` };
  return { tell: next.tell, next };
}

async function doMove(move) {
  if (busy) return;
  const part = Object.values(chats).find((p) => p.key === move.who);
  if (!await ready()) return;
  if (move.call) return void part.phone.button.click();
  if (move.photo) return void await sendSample(part, move.photo);
  if (move.morning) return void await act(async () => { await call("/demo/morning", {}); dawn = Date.now(); });
  await send(part, move.say);
}

// The same call without a microphone: made-up lines from the sample file, and it says so.
async function exampleCall(part) {
  const panel = part.phone.panel, lines = sceneNow().example, quick = matchMedia("(prefers-reduced-motion: reduce)").matches;
  hangUp();
  const mine = onExample = {};
  rang(part.key);
  panel.replaceChildren(callee());
  panel.hidden = false;
  panel.closest(".chat").classList.add("calling");
  line(panel, "An example. Nobody is on the line.", "state");
  draw();
  for (const [i, text] of lines.entries()) {
    if (!quick) await new Promise((done) => setTimeout(done, i ? 1900 : 700));
    if (!panel.isConnected || onExample !== mine) return;       // they went on to something else
    line(panel, `${i % 2 ? "You" : "Saathi"}: ${text}`);
  }
  line(panel, "The example has ended.", "state");
  backToChat(panel);
  onExample = false; callDone = true;
  draw();
}

document.addEventListener("leftcall", () => { if (!onExample) return; onExample = false; calls.pop(); draw(); });

const showOffers = (yes) => { alone = !yes; draw(); };

function drawScenes() {
  $("scenes").replaceChildren(...place.scenes.map((s, i) => {
    const b = el("button", { type: "button", onclick: () => pickScene(i) }, el("strong", { textContent: s.name }), el("span", { textContent: s.sub }));
    b.setAttribute("aria-pressed", i === scene);
    return b;
  }));
}

function drawOver(now) {
  const s = sceneNow();
  $("over").hidden = !now.over;
  if (now.over) $("over").replaceChildren(el("div", {}, el("small", { textContent: "By hand, the same thing often goes like this" }), el("p", { textContent: s.hand })),
    el("button", { type: "button", className: "pill dark", textContent: s.onward, onclick: () => { pickScene((scene + 1) % place.scenes.length); $("scenes").scrollIntoView({ block: "start" }); } }));
}

function newThing() {
  const tags = from() && from().tags;
  return state && tags ? state.board.things.find((t) => !tags.includes(t.tag)) : null;
}

// The asset this situation is about: a new one, the one it names, or one with a fault.
function drawRecord(box) {
  const s = sceneNow(), things = state ? state.board.things : [];
  const thing = s.thing ? things.find((t) => t.tag === s.thing) : newThing();
  const row = (k, v) => v && el("div", {}, el("dt", { textContent: k }), el("dd", { textContent: v }));
  box.replaceChildren(el("header", { className: "owner" }, el("span", { className: "face letter", textContent: "A", ariaHidden: "true" }), el("div", {}, el("strong", { textContent: "Asset record" }), el("small", { textContent: "What is known about it" }))),
    el("div", { className: "record" }, el("h3", { textContent: thing ? thing.name : s.thing ? "From the records" : "A new asset" }), el("p", { textContent: thing ? `${thing.tag}, ${thing.place}` : s.thing ? "It opens when you write or call" : "Not on record yet" }),
      thing && el("dl", {}, row("Covered by", thing.cover || "No warranty or AMC"), row("Covered until", thing.until), row("Now", thing.problem || "Nothing reported"), row("Where it stands", thing.stands))));
}
