"use strict";
// What happens at the place. A visitor picks a situation; then the phones themselves are the control.
// A situation is in the place's own sample file. Nothing is counted: what comes next is read from the chats.
const PATIENCE = 12000;    // ms: longer than this we do not wait for a reply
let scene = 0, lastMove = "", callDone = false, onExample = false, dawn = 0;
let alone = false;         // the visitor closed the suggestions, to write or speak in their own words
let calls = [];            // each call in this situation: who rang, and the last message before it
// Kept for every tab of this browser, as the copy itself is: a new tab shows the steps of the chat it brings back.
const kept = () => JSON.parse(localStorage.getItem("scenes") || "{}");
const from = () => kept()[scene];
const keep = (all) => localStorage.setItem("scenes", JSON.stringify(all));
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
  pickMore(false);
  seen.left = seen.right = 0;
  showSides();
  showSide("left");
  draw();
  lookReport();
}

const rang = (key) => { const talk = state ? state.talk : []; calls.push({ key, at: talk.length ? talk[talk.length - 1].at : "" }); };
const skipped = () => (from() || {}).later || [];          // { at, hours }: some hours passed after that message
// What the chats show between messages: hours that passed, or a new day.
const breaks = () => [...(from() && sceneNow().moves.some((m) => m.morning) ? [{ at: from().at, text: "The next morning", day: true }] : []), ...skipped().map((s) => ({ at: s.at, text: `${s.hours} hours later` }))];
const vendorKeys = () => place.people.filter((p) => p.role === "vendor").map((p) => p.key);
const since = () => { const b = from(); return state && b ? state.talk.filter((m) => m.at > b.at) : []; };
const question = (key) => { const last = state && state.talk.filter((m) => m.who === key).pop(); return last && !last.mine && (last.buttons || []).length ? last : null; };

// A reply is still on its way: somebody wrote just now. A paper gets two: that it is being read, and what it says.
function unanswered(talk) {
  const mark = (skipped().slice(-1)[0] || { at: "" }).at;
  if (dawn && Date.now() - dawn < PATIENCE && !talk.some((m) => !m.mine && m.at > mark)) return true;
  return [...new Set(talk.map((m) => m.who))].some((who) => {
    const theirs = talk.filter((m) => m.who === who), at = theirs.findLastIndex((m) => m.mine), last = theirs[at];
    return at >= 0 && theirs.length - at - 1 < (last.photo ? 2 : 1) && Date.now() - Date.parse(last.at) < PATIENCE * (last.photo ? 5 : 1);
  });
}

function whatNow() {
  if (isReport()) return reportNow(sceneNow());
  const s = sceneNow(), talk = since(), name = (key) => place.people.find((p) => p.key === key).name;
  let at = "", skips = 0;
  const theirs = s.right ? vendorKeys() : [];           // a second vendor may come into it
  const next = s.moves.find((move) => {                 // the first one that nobody has done yet
    if (move.call) return !callDone;
    const did = move.later ? skipped()[skips++] && talk.find((m) => !m.mine && m.who === move.later && m.at > skipped()[skips - 1].at)
      : move.morning ? talk.find((m) => !m.mine && m.who === move.who)
      : talk.find((m) => m.mine && m.who === move.who && m.at > at && (move.photo ? m.photo : !isTap(m, state.talk)));
    if (did) at = did.at;
    return !did;
  });
  const needs = next ? next.later ? s.right : theirs.includes(next.who) && next.who : s.right;      // who has to hear of it now
  const told = needs && talk.some((m) => !m.mine && m.who === needs), soon = (m) => Date.now() - Date.parse(m.at) < PATIENCE;
  const last = talk.filter((m) => m.mine).pop(), hours = skipped().slice(-1)[0];
  const reply = last && talk.find((m) => !m.mine && m.who === last.who && m.at > last.at);
  const named = needs && reply && !`${reply.text} ${reply.english || ""}`.includes("No vendor has been told") && `${reply.text} ${reply.english || ""}`.includes(name(needs));     // not every yes goes to a vendor
  if (!told && named && isYes(last) && soon(last) && !(hours && last.at <= hours.at)) return { tell: `Sending to ${name(needs)}\u2026`, working: true };
  if (busy || talk.some((m) => m.waiting) || unanswered(talk)) return { tell: "Asset Saathi is working on it.", working: true };
  if (live || onExample) return { tell: next ? next.tell : "" };
  const asked = [s.left, ...theirs].find((key) => key && talk.length && question(key) && talk.includes(question(key)));
  if (asked) return { tell: `Asset Saathi asks before it does anything. Answer for ${name(asked)}.`, asked };
  const taps = talk.filter((m) => isTap(m, state.talk)), refused = taps.length && !isYes(taps[taps.length - 1]);
  if (refused && (!next || next.later || theirs.includes(next.who))) return { tell: "With a no, nothing is saved or sent. Write again in your own words, or pick another situation." };
  if (!next && !s.right && !s.thing && !newThing()) return { tell: `It is not saved yet. Go on in ${name(s.left)}’s chat.` };
  if (!next && needs && !told && talk.length && soon(talk[talk.length - 1])) return { tell: "Asset Saathi is working on it.", working: true };
  if (!next && (told || !needs || !talk.length)) return { tell: s.end, over: true };
  const other = place.people.map((p) => p.key).find((key) => key !== s.left && talk.includes(question(key)));       // it went to somebody whose phone is not shown
  if (other) return { tell: `Now ${name(other)} has a question to answer. Tap ${name(s.left)}’s name and choose ${name(other)}.` };
  if (needs && !told) return { tell: `Nothing has gone to ${name(needs)} yet. Go on in ${name(last && !theirs.includes(last.who) ? last.who : s.left)}’s chat.` };
  return { tell: next.tell, next };
}

async function doMove(move) {
  if (busy) return;
  const part = Object.values(chats).find((p) => p.key === move.who);
  if (!await ready()) return;
  if (move.later) return void await letHoursPass();
  if (move.call) return void part.phone.button.click();
  if (move.photo) return void await sendSample(part, move.photo);
  if (move.morning) return void await act(async () => { await call("/demo/morning", {}); dawn = Date.now(); });
  await send(part, move.say);
}

// Some hours at once. The mark is the last message before them: what comes after it is what the hours brought.
const letHoursPass = () => act(async () => {
  const talk = state.talk, at = talk.length ? talk[talk.length - 1].at : "";
  const { hours } = await call("/demo/later", {});
  keep({ ...kept(), [scene]: { ...from(), later: [...skipped(), { at, hours }] } });
  dawn = Date.now();
});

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
    const b = el("button", { type: "button", onclick: () => { pickScene(i); openPlay(); } }, el("strong", { textContent: s.name }), el("span", { textContent: s.sub }));
    b.setAttribute("aria-pressed", i === scene);
    return b;
  }));
}

function drawOver(now) {
  const s = sceneNow();
  $("over").hidden = !now.over;
  if (now.over) $("over").replaceChildren(el("div", {}, el("small", { textContent: "By hand, the same thing often goes like this" }), el("p", { textContent: s.hand })),
    el("button", { type: "button", className: "pill dark", textContent: s.onward, onclick: () => { pickScene((scene + 1) % place.scenes.length); if (!opened()) $("play").scrollIntoView({ block: "start" }); } }));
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
    el("div", { className: "record" }, el("h3", { textContent: thing ? thing.name : s.thing ? "From the records" : "A new asset" }), el("p", { textContent: thing ? [thing.tag, thing.place].filter(Boolean).join(", ") : s.thing ? "It opens when you write or call" : "Not on record yet" }),
      thing && el("dl", {}, row("Covered by", thing.cover || "No warranty or AMC"), row("Covered until", thing.until), row("Now", thing.problem || "Nothing reported"), row("Where it stands", thing.stands))));
}
