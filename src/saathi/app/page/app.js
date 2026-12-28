"use strict";
// Everything a person wrote is put on the page as text, never as HTML.
const $ = (id) => document.getElementById(id);
const el = (tag, props = {}, ...children) => {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children.filter((c) => c !== null && c !== undefined && c !== false));
  return node;
};
const ROLES = { staff: "Maintenance staff", manager: "Owner and admin", vendor: "Vendor" };
const chats = {};          // left, right -> the parts of that phone
let places = [], place = null;
let state = null, busy = false, timer = 0, noteTimer = 0, asked = 0;

function note(text) {
  $("note").textContent = text;
  clearTimeout(noteTimer);
  noteTimer = setTimeout(() => { $("note").textContent = ""; }, 6000);
}

async function call(path, body) {
  const options = body instanceof Blob ? { method: "POST", headers: { "Content-Type": body.type }, body } : body ? { method: "POST", headers: { "Content-Type": "application/json", "X-Saathi": "1" }, body: JSON.stringify(body) } : {};
  const r = await fetch(path, options);
  const got = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof got.detail === "string" ? got.detail : "That did not work. Please try again.");
  return got;
}

// One thing at a time. True when it went well.
async function act(work) {
  if (busy) return false;
  busy = true;
  draw();
  let well = true;
  try { await work(); await look(); } catch (e) { well = false; note(e.message); }
  busy = false;
  draw();
  return well;
}

// A visitor gets a copy of the place only when they first do something, not when they only read.
async function ready() {
  if (state) return true;
  localStorage.removeItem("scenes");
  return await act(() => call("/demo/start", { place: place.id })) && Boolean(state);
}

function forget() {
  hangUp(); stopNote(false); clearTimeout(timer); asked++;
  clearTimeout(reportTimer); report = null;
  state = null; scene = 0; lastMove = ""; callDone = onExample = false; dawn = 0; calls = [];
  localStorage.removeItem("scenes");
}

function choose(id) {
  place = places.find((p) => p.id === id);
  $("places").value = id;
  $("question").textContent = place.question;
  seen.left = seen.right = 0;
  drawStory();
  showSides();
  showSide("left");
  draw();
}

// Whose place this is, and why it needs help. The words are in the place's own sample file.
function drawStory() {
  const s = place.story;
  $("sort").textContent = s.sort;
  $("title").textContent = s.title;
  $("tale").textContent = s.tale;
  $("trouble").replaceChildren(...s.trouble.map((t) => el("li", { textContent: t })));
  $("follow").textContent = s.follow;
  document.querySelectorAll(".here").forEach((line, i) => { line.textContent = s.inside[i]; });
  $("cast").replaceChildren(...place.people.map((p) => el("div", {}, el("span", { className: "face letter " + p.role, textContent: p.name[0], ariaHidden: "true" }),
    el("div", {}, el("dt", { textContent: p.name }), el("dd", { textContent: s.cast[p.key] })))));
}

function showSides() {
  const s = sceneNow();
  for (const side of ["left", "right"]) {
    const box = $(side);
    delete box.dataset.drawn;
    if (!s[side] || isReport()) { delete chats[side]; continue; }
    const people = place.people.filter((p) => (p.role === "vendor") === (place.people.find((x) => x.key === s[side]).role === "vendor"));
    chats[side] = phoneOf(box, people);
    chats[side].key = chats[side].pick.value = s[side];
  }
}

function phoneOf(box, people) {
  const log = el("div", { className: "log", tabIndex: 0 }), offer = el("div", { className: "offer" });
  const input = el("input", { maxLength: 500, autocomplete: "off", placeholder: "Message", enterKeyHint: "send", dir: "auto" });
  const part = { box, log, offer, input, people, drawn: "", face: el("span", { className: "face letter", ariaHidden: "true" }), role: el("small"),
    pick: el("select", { onchange: () => { part.key = part.pick.value; input.value = ""; draw(); } }, ...people.map((p) => el("option", { value: p.key, textContent: p.name }))) };
  part.pick.setAttribute("aria-label", "Whose phone");
  log.setAttribute("aria-label", "Chat with Asset Saathi");
  input.setAttribute("aria-label", "Message to Asset Saathi");
  const voice = noteButton("this person", (sound) => sendNote(part, sound));
  const sendIt = el("button", { className: "send", textContent: "Send", hidden: true });
  input.oninput = () => { sendIt.hidden = !input.value.trim(); };
  part.clear = () => { input.value = ""; sendIt.hidden = true; };
  part.phone = callButton(() => part.key, "this person");
  box.replaceChildren(el("header", { className: "owner" }, part.face, el("div", {}, part.pick, part.role)),
    el("div", { className: "chat phone" }, el("header", {}, el("span", { className: "face" }, el("img", { src: "/page/mark.svg", alt: "" })), el("div", {}, el("strong", { textContent: "Asset Saathi" }), el("small", { textContent: "WhatsApp business" })), part.phone.button, part.phone.close),
      part.phone.panel, log, offer, el("form", { onsubmit: async (e) => { e.preventDefault(); if (input.value.trim() && await ready()) send(part, input.value); } }, input, attach(part), voice.button, sendIt, voice.bar)));
  new ResizeObserver(() => { log.scrollTop = log.scrollHeight; }).observe(log);      // the newest message stays in view
  return part;
}

// A camera button, which opens the camera or the photos on a phone.
function attach(part) {
  const file = el("input", { type: "file", accept: "image/*", hidden: true, onchange: async () => { const photo = file.files[0]; file.value = ""; if (photo && await ready()) sendPhoto(part, photo); } });
  const button = el("button", { type: "button", className: "clip", onclick: () => file.click() }, icon("M2,7 h4 l2,-3 h8 l2,3 h4 v13 h-20 z", "M12,17 a4,4,0,1,0,0,-8 a4,4,0,1,0,0,8"));
  button.setAttribute("aria-label", "Send a photo");
  part.camera = el("span", { className: "attach" }, button, file);
  return part.camera;
}

function icon(...lines) {
  const NS = "http://www.w3.org/2000/svg", svg = document.createElementNS(NS, "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  for (const d of lines) { const p = document.createElementNS(NS, "path"); p.setAttribute("d", d); svg.append(p); }
  return svg;
}

// Made smaller here, so that it is quick on a phone's connection.
async function smaller(photo) {
  const image = await createImageBitmap(photo).catch(() => { throw new Error("I could not open this photo. Please choose a JPEG or PNG."); });
  const scale = Math.min(1, 2000 / Math.max(image.width, image.height));
  const canvas = el("canvas", { width: Math.round(image.width * scale), height: Math.round(image.height * scale) });
  canvas.getContext("2d").drawImage(image, 0, 0, canvas.width, canvas.height);
  return new Promise((done) => canvas.toBlob(done, "image/jpeg", 0.86));
}

const sendPhoto = (part, photo) => act(async () => {
  await call(`/demo/photo?${new URLSearchParams({ who: part.key, text: part.input.value.trim() })}`, await smaller(photo));
  part.clear();
});

const sendSample = async (part, name) => {
  try { await sendPhoto(part, await (await fetch(`/demo/papers/${name}`)).blob()); } catch (e) { note(e.message); }
};

async function sendNote(part, sound) {
  if (busy) return note("Please wait for the last message to go, then record again.");
  if (!await ready()) return;
  note("Listening to your voice note");
  if (await act(() => call(`/demo/voice-note?${new URLSearchParams({ who: part.key })}`, sound))) note("");
}

// One sound at a time. A second tap on the same message starts it again.
let playing = null;
async function hear(id) {
  if (playing) playing.pause();
  playing = new Audio(`/demo/speech/${encodeURIComponent(id)}`);
  try { await playing.play(); } catch (e) { note("This could not be read aloud just now."); }
}

const send = (part, text, tap = false) => act(async () => {
  await call("/demo/send", { who: part.key, text, tap });
  if (!tap) part.clear();
});

async function look() {
  clearTimeout(timer);
  const mine = ++asked;
  try {
    const got = await call(`/demo/state?seen=${encodeURIComponent(state ? state.mark : "")}`);
    if (mine !== asked) return;                       // a newer look is on its way
    if (!got.started) { if (state) { note("This copy has ended. Your next tap starts a new one."); forget(); choose(place.id); } return; }
    if (!got.same) {
      state = got;
      if (place.name !== got.place) choose(places.find((p) => p.name === got.place).id);
      if (!from()) beginScene();
      draw();
    }
    else if ($("tell").textContent !== whatNow().tell) draw();      // it no longer waits for a reply
  } catch (e) { if (mine !== asked) return; }
  if (!document.hidden) timer = setTimeout(look, state && whatNow().working ? 700 : 2000);
}

function draw() {
  if (!place) return;
  const now = whatNow();
  const move = now.next ? `${scene}.${sceneNow().moves.indexOf(now.next)}` : now.asked ? `${scene}.${now.asked}.${question(now.asked).id}` : "";
  if (move && move !== lastMove) {                    // it is somebody's turn: show their phone
    const key = now.next ? now.next.who : now.asked, side = chats.right && vendorKeys().includes(key) ? "right" : "left", first = !lastMove;
    lastMove = move;
    chats[side].key = chats[side].pick.value = key;
    if (!first || opened()) showSide(side);
  }
  drawScenes();
  if ($("tell").textContent !== now.tell) $("tell").textContent = now.tell;
  for (const part of Object.values(chats)) drawChat(part, now);
  if (isReport()) drawReport();
  else if (!sceneNow().right) drawRecord($("right"));
  const lines = isReport() ? reportLines() : linesOf(since(), place.people, calls, sceneNow().moves.some((m) => m.morning), skipped(), state ? state.board.things : []);
  drawInside(lines, isReport());
  document.querySelector(".stage").classList.toggle("going", lines.length > 0);
  drawOver(now);
  $("now").textContent = sceneNow().name;
  $("start").textContent = `Start: ${sceneNow().name.toLowerCase()}`;
  drawTabs();
  $("left-over").textContent = state ? `${state.left} messages left in this copy.` : "";
}

// As WhatsApp shows it: *bold*, and a point for "- ". Built as text, never as HTML.
function shown(text) {
  return text.replace(/^- /gm, "\u2022 ").split(/(?<![\p{L}\p{N}*])\*([^*\n]+)\*(?![\p{L}\p{N}*])/u).map((part, i) => i % 2 ? el("b", { textContent: part }) : part);
}

function drawChat(part, now) {
  const me = place.people.find((p) => p.key === part.key), talk = state ? state.talk.filter((m) => m.who === me.key) : [];
  const step = now.next && now.next.who === me.key ? now.next : null, offer = alone ? null : step, waiting = Boolean(now.working && talk.length && talk[talk.length - 1].mine);
  const drawn = JSON.stringify([me.key, talk, step, alone, busy, waiting, canCall, state && state.speak, breaks()]);
  if (drawn === part.drawn) return;
  part.drawn = drawn;
  part.face.textContent = me.name[0];
  part.role.textContent = ROLES[me.role];
  part.box.setAttribute("aria-label", `${me.name}’s phone`);
  part.camera.hidden = me.role === "vendor";
  const open = question(me.key), rows = [];
  const pauses = breaks().filter((b) => b.day || talk.length && b.at > talk[0].at);      // hours mean nothing before the first message
  const pause = (at) => { while (pauses.length && (!at || at > pauses[0].at)) rows.push(el("p", { className: "later", textContent: pauses.shift().text })); };
  let spoke = false;                                  // whoever sent a voice note can also hear the answers
  for (const m of talk) {
    pause(m.at);
    if (m.mine && !m.tapped) spoke = m.heard;
    if (m.photo) rows.push(el("img", { className: "msg mine photo", src: `/demo/photo/${encodeURIComponent(m.photo)}`, alt: "A photo that was sent" }));
    const english = m.english && !m.text.endsWith(m.english);
    if (m.text) rows.push(el("div", { className: m.mine ? "msg mine" : "msg", dir: "auto" }, m.heard && el("small", { className: "spoken" }, micIcon(), "Voice note"), el("div", {}, ...shown(m.text)),
      english && el("small", { className: "english", dir: "ltr", textContent: `In English: ${m.english}` }),
      !m.mine && spoke && state.speak && !m.mute && el("button", { type: "button", className: "hear", dir: "ltr", textContent: "\u25b6 Hear it", onclick: () => hear(m.id) }),
      m === open && el("div", { className: "answers" }, ...m.buttons.map((b, i) => el("button", { type: "button", className: i ? "" : "first", disabled: busy, textContent: b.title, onclick: () => send(part, b.id, true) })))));
  }
  if (talk.length) pause();
  if (waiting) rows.push(el("div", { className: "msg typing", textContent: "typing…" }));
  if (!rows.length) rows.push(el("p", { className: "empty", textContent: me.role === "vendor" ? `${me.name} hears from Asset Saathi only after somebody says yes.` : "" }));
  part.log.replaceChildren(...rows);
  part.log.scrollTop = part.log.scrollHeight;
  const example = offer && offer.call && el("button", { type: "button", className: "quiet", textContent: "No microphone? See an example call", onclick: () => exampleCall(part) });
  part.offer.replaceChildren(...(offer ? [crossButton("Close the suggestion", () => { showOffers(false); part.input.focus({ preventScroll: true }); })] : step ? [el("button", { type: "button", className: "again", textContent: "Show suggestions", onclick: () => showOffers(true) })] : []), ...(offer && offer.call && !canCall ? [example] : offer ? [el("button", { type: "button", onclick: () => doMove(offer) },
    el("span", { textContent: offer.call ? "Tap to phone" : offer.photo ? "Tap to send this photo" : offer.morning ? "Tap to let the day begin" : offer.later ? "Tap to skip ahead" : `Tap to write it as ${me.name}` }),
    el("strong", { textContent: offer.call ? "Call Asset Saathi" : offer.say ? `“${offer.say}”` : offer.means }), offer.say && offer.means && el("span", { textContent: `In English: ${offer.means}` })), ...(example ? [example] : [])] : []));
}

$("depth").onclick = () => { deep = !deep; $("depth").setAttribute("aria-pressed", deep); $("depth").textContent = deep ? "Hide details" : "Show all details"; draw(); };
$("panel").onclick = async () => {
  if (!await ready()) return;
  call("/demo/panel", {}).then(() => { sessionStorage.setItem("practice", "1"); location.href = "/admin/"; }).catch((e) => note(e.message));
};
// The same place, as new: everything said and done in this copy is left behind.
$("reset").onclick = () => {
  if (busy || state && state.talk.length && !confirm("Start again? All chats and repairs in this copy are cleared.")) return;
  forget(); choose(place.id);
};
$("places").onchange = () => { if (busy) { $("places").value = place.id; return; } forget(); choose($("places").value); };
document.addEventListener("calling", () => { if (live) rang(live.who); draw(); });
document.addEventListener("hungup", (e) => { callDone = callDone || e.detail; if (!e.detail) calls.pop(); draw(); });   // nobody talked: it was no call
document.addEventListener("visibilitychange", () => { if (!document.hidden && state) look(); });
const begin = async () => {
  places = await call("/demo/places");
  $("places").replaceChildren(...places.map((p) => el("option", { value: p.id, textContent: p.name })));
  $("places").hidden = $("which").hidden = places.length < 2;
  choose(places[0].id);
  await look();
};
document.addEventListener("DOMContentLoaded", () => begin().catch((e) => note(e.message)));   // when every script is here
