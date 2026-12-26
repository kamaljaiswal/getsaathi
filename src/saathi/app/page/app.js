"use strict";
// Everything a person wrote is put on the page as text, never as HTML.
const $ = (id) => document.getElementById(id);
const el = (tag, props = {}, ...children) => {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children.filter((c) => c !== null && c !== undefined && c !== false));
  return node;
};
const ROLES = {
  staff: ["Staff", "Say what is broken."],
  manager: ["Manager", "Ask what ends soon, or report something."],
  vendor: ["Vendor", "Vendors hear from Saathi only after somebody says yes."],
};
const chats = {};          // role -> its parts on the page
let everyThing = false;    // the board shows what needs attention, until asked for all
let state = null, timer = 0, noteTimer = 0, tab = "staff", asked = 0;

// The place's own colour and logo, when it has them.
function wear(brand) {
  const root = document.documentElement.style;
  if (brand) { root.setProperty("--brand", brand.colour); root.setProperty("--on-brand", "#ffffff"); } else { root.removeProperty("--brand"); root.removeProperty("--on-brand"); }
  $("logo").hidden = !brand;
  if (brand) $("logo").src = `/api/pictures/${brand.logo}`;
}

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

async function welcome() {
  state = null;
  $("demo").hidden = $("panel").hidden = $("morning").hidden = $("again").hidden = $("reset").hidden = true;
  $("welcome").hidden = false;
  $("place").textContent = "";
  wear(null);
  $("places").replaceChildren(...(await call("/demo/places")).map((p) =>
    el("button", { type: "button", onclick: () => start(p.id) }, p.logo && el("img", { src: `/api/pictures/${p.logo}`, alt: "" }), el("b", { textContent: p.name }),
      el("span", { textContent: `${p.about}. ${p.things} things to look after.` }))));
}

async function start(place) {
  const buttons = $("places").querySelectorAll("button");
  buttons.forEach((b) => { b.disabled = true; });
  try {
    await call("/demo/start", { place });
    build();
    await look();
  } catch (e) { note(e.message); }
  buttons.forEach((b) => { b.disabled = false; });
}

function build() {
  state = null;
  tab = "staff";
  document.querySelector(".chats").replaceChildren(...Object.entries(ROLES).map(([role, [title]]) => {
    const log = el("div", { className: "log", tabIndex: 0 });
    log.setAttribute("aria-label", `${title}'s chat`);
    const input = el("input", { maxLength: 500, autocomplete: "off", placeholder: "Write a message", enterKeyHint: "send" });
    input.setAttribute("aria-label", `Message as ${title.toLowerCase()}`);
    const part = chats[role] = { log, input, title: el("h2"), tries: el("div", { className: "tries" }), key: null, seen: 0,
      pick: el("select", { hidden: true, onchange: () => { part.key = part.pick.value; part.input.value = ""; draw(); } }) };
    part.pick.setAttribute("aria-label", `Which ${title.toLowerCase()}`);
    input.dir = "auto";
    const voice = noteButton(title, (sound) => sendNote(role, sound));
    const form = el("form", { onsubmit: (e) => { e.preventDefault(); send(role, input.value); } }, attach(role), voice.button, input, el("button", { textContent: "Send" }), voice.bar);
    const phone = callButton(() => part.key, title);
    return part.box = el("section", { className: "chat" }, el("header", {}, part.title, part.pick, phone.button), phone.panel, log, part.tries, form);
  }));
  document.querySelector(".tabs").replaceChildren(...[...Object.entries(ROLES).map(([k, v]) => [k, v[0]]), ["board", "Board"]].map(([k, name]) => {
    const b = el("button", { type: "button", textContent: name, onclick: () => { tab = k; draw(); } });
    b.setAttribute("role", "tab");
    b.dataset.tab = k;
    return b;
  }));
}

// A clip button, which opens the camera or the photos on a phone.
function attach(role) {
  const file = el("input", { type: "file", accept: "image/*", hidden: true, onchange: () => { if (file.files[0]) sendPhoto(role, file.files[0]); file.value = ""; } });
  const button = el("button", { type: "button", className: "clip", textContent: "Photo", onclick: () => file.click() });
  button.setAttribute("aria-label", `Send a photo as ${ROLES[role][0].toLowerCase()}`);
  return el("span", { className: "attach", hidden: role === "vendor" }, button, file);
}

// Made smaller here, so that it is quick on a phone's connection.
async function smaller(photo) {
  const image = await createImageBitmap(photo).catch(() => { throw new Error("I could not open this photo. Please choose a JPEG or PNG."); });
  const scale = Math.min(1, 2000 / Math.max(image.width, image.height));
  const canvas = el("canvas", { width: Math.round(image.width * scale), height: Math.round(image.height * scale) });
  canvas.getContext("2d").drawImage(image, 0, 0, canvas.width, canvas.height);
  return new Promise((done) => canvas.toBlob(done, "image/jpeg", 0.86));
}

async function sendPhoto(role, photo) {
  const part = chats[role];
  if (part.busy) return;
  part.busy = true;
  try {
    await call(`/demo/photo?${new URLSearchParams({ who: part.key, text: part.input.value.trim() })}`, await smaller(photo));
    part.input.value = "";
    await look();
  } catch (e) { note(e.message); }
  part.busy = false;
}

async function sendNote(role, sound) {
  const part = chats[role];
  if (part.busy) return note("Please wait for the last message to go, then record again.");
  part.busy = true;
  note("Listening to your voice note");
  try {
    await call(`/demo/voice-note?${new URLSearchParams({ who: part.key })}`, sound);
    note("");
    await look();
  } catch (e) { note(e.message); }
  part.busy = false;
}

async function sendSample(role, name) {
  try { await sendPhoto(role, await (await fetch(`/demo/papers/${name}`)).blob()); } catch (e) { note(e.message); }
}

async function send(role, text, tap = false) {
  const part = chats[role];
  if (!text.trim() || part.busy) return;
  part.busy = true;
  try {
    await call("/demo/send", { who: part.key, text, tap });
    if (!tap) part.input.value = "";
    await look();
  } catch (e) { note(e.message); }
  part.busy = false;
}

async function look() {
  clearTimeout(timer);
  const mine = ++asked;
  try {
    const got = await call(`/demo/state?seen=${encodeURIComponent(state ? state.mark : "")}`);
    if (mine !== asked) return;                       // a newer look is on its way
    if (!got.started) { if (state) note("This copy has ended."); return void await welcome(); }
    if (!got.same) { if (!chats.staff) build(); show(got); }
  } catch (e) { if (mine !== asked) return; }
  if (!document.hidden) timer = setTimeout(look, state && state.talk.some((m) => m.waiting) ? 700 : 2000);
}

function show(got) {
  const before = state;
  state = got;
  $("welcome").hidden = true;
  $("demo").hidden = $("panel").hidden = $("morning").hidden = $("again").hidden = $("reset").hidden = false;
  $("place").textContent = got.place;
  wear(got.brand);
  for (const [role, part] of Object.entries(chats)) {
    const people = got.people.filter((p) => p.role === role);
    if (!people.some((p) => p.key === part.key)) part.key = people[0] && people[0].key;
    // Somebody else of this role has just got a message: show them, unless you are writing.
    const known = new Set(before ? before.talk.map((m) => m.id) : []);
    const fresh = got.talk.filter((m) => !m.mine && !known.has(m.id) && people.some((p) => p.key === m.who)).pop();
    if (fresh && fresh.who !== part.key && !part.input.value) part.key = fresh.who;
    part.pick.replaceChildren(...people.map((p) => el("option", { value: p.key, textContent: p.name })));
    part.pick.value = part.key;
    part.pick.hidden = people.length < 2;
  }
  draw();
}

function draw() {
  if (!state) return;
  drawTour();
  drawJourney(state.board.repairs);
  for (const [role, part] of Object.entries(chats)) drawChat(role, part);
  drawBoard();
  $("board").classList.toggle("off", tab !== "board");
  $("left").textContent = `${state.left} messages left in this copy.`;
}

// As WhatsApp shows it: *bold*, and a point for "- ". Built as text, never as HTML.
function shown(text) {
  return text.replace(/^- /gm, "\u2022 ").split(/(?<![\p{L}\p{N}*])\*([^*\n]+)\*(?![\p{L}\p{N}*])/u).map((part, i) => i % 2 ? el("b", { textContent: part }) : part);
}

function drawChat(role, part) {
  const me = state.people.find((p) => p.key === part.key);
  if (!me) return;
  const talk = state.talk.filter((m) => m.who === part.key);
  const [title, hint] = ROLES[role];
  part.title.replaceChildren(el("span", { className: "face", ariaHidden: "true", textContent: me.name.split(/\s+/).slice(0, 2).map((w) => w[0].toUpperCase()).join("") }), me.name, el("small", { textContent: title }));
  const rows = [];
  for (const m of talk) {
    if (m.photo) rows.push(el("img", { className: "msg mine photo", src: `/demo/photo/${encodeURIComponent(m.photo)}`, alt: "A photo that was sent" }));
    if (m.text) rows.push(el("div", { className: m.mine ? "msg mine" : "msg", dir: "auto" }, m.heard && el("small", { className: "spoken" }, micIcon(), "Voice note"), ...shown(m.text)));
    if (m.english && !m.text.endsWith(m.english)) rows.push(el("div", { className: "english", textContent: `In English: ${m.english}` }));
    if (m.did) rows.push(el("div", { className: "did", textContent: did(m.did) }));
  }
  const last = talk[talk.length - 1];
  if (last && !last.mine && last.buttons && last.buttons.length) rows.push(el("div", { className: "answers" }, ...last.buttons.map((b) =>
    el("button", { type: "button", textContent: b.title, onclick: () => send(role, b.id, true) }))));
  if (talk.some((m) => m.waiting)) rows.push(el("div", { className: "typing", textContent: "Saathi is writing" }));
  if (!rows.length) rows.push(el("p", { className: "empty", textContent: hint }));
  part.log.replaceChildren(...rows);
  part.log.scrollTop = part.log.scrollHeight;
  const said = new Set(talk.filter((m) => m.mine).map((m) => m.text));
  const tries = role === "vendor" && !talk.length ? [] : me.try.filter((t) => t.photo ? !talk.some((m) => m.photo) : !said.has(t)).slice(0, 2);
  part.tries.replaceChildren(...tries.map((t) => t.photo ? el("button", { type: "button", textContent: t.name, onclick: () => sendSample(role, t.photo) }) : el("button", { type: "button", textContent: t,
    onclick: () => { part.input.value = t; part.input.focus(); } })));
  const heard = state.talk.filter((m) => !m.mine && state.people.some((p) => p.role === role && p.key === m.who)).length;
  part.box.classList.toggle("off", tab !== role);
  const button = document.querySelector(`[data-tab="${role}"]`);
  if (tab === role || matchMedia("(min-width: 901px)").matches) part.seen = heard;
  button.classList.toggle("new", heard > part.seen);
  document.querySelectorAll(".tabs button").forEach((b) => b.setAttribute("aria-selected", b.dataset.tab === tab));
}

function did(d) {
  const agents = d.agents.map((a) => a[0].toUpperCase() + a.slice(1) + " agent");
  const time = `${(d.ms / 1000).toFixed(1)} s`;
  if (!agents.length && d.tools.length) return [...new Set(d.tools), time].join(", ");
  return agents.length ? [...new Set(agents), ...new Set(d.tools), time].join(", ") : `Handled without an agent, ${time}`;
}

function drawBoard() {
  const b = state.board, manager = state.people.find((p) => p.role === "manager");
  const count = (n, one, many) => el("span", {}, el("b", { textContent: n }), ` ${n === 1 ? one : many}`);
  const row = (t) => el("tr", {},
    el("td", {}, t.name, el("small", { textContent: t.place })),
    el("td", {}, t.cover || "No warranty or AMC", t.until && el("small", {}, t.soon ? el("span", { className: "tag soon", textContent: `Ends ${t.until}` }) : `Until ${t.until}`)),
    el("td", {}, t.problem ? el("span", { className: "tag bad", textContent: t.problem }) : "Nothing reported", t.stands && el("small", { textContent: t.stands })));
  const closed = b.closed.map((x) => el("li", { textContent: `${x.name}: ${x.problem}. ${x.paid && x.paid !== "0" ? `Paid ₹${Number(x.paid).toLocaleString("en-IN")}` : "Paid nothing"}${x.vendor ? `, ${x.vendor}` : ""}.` }));
  const shown = b.things.filter((t) => everyThing || t.problem || t.soon);
  const more = el("button", { type: "button", className: "quiet", textContent: everyThing ? "Show only what needs attention" : `Show all ${b.things.length}`,
    onclick: () => { everyThing = !everyThing; drawBoard(); } });
  $("board").replaceChildren(
    el("h2", { textContent: `${manager.name}'s board` }),
    el("p", { className: "sum" }, count(b.broken, "thing to repair", "things to repair"), ", ", count(b.ending, "cover ends", "covers end"), " within 30 days, ", el("b", { textContent: `₹${Number(b.spent).toLocaleString("en-IN")}` }), " paid for repairs."),
    shown.length ? el("div", { className: "scroll" }, el("table", {},
      el("thead", {}, el("tr", {}, ...["What", "Covered by", "Now"].map((h) => el("th", { textContent: h, scope: "col" })))),
      el("tbody", {}, ...shown.map(row)))) : el("p", { className: "sum", textContent: "Nothing needs attention now." }),
    more,
    ...(closed.length ? [el("h2", { textContent: "Closed" }), el("ul", {}, ...closed)] : []));
}

const view = (box, name) => { $(box).onchange = () => document.querySelector(".chats").classList.toggle(name, $(box).checked); $(box).onchange(); };
view("in-english", "with-english");
view("steps-on", "with-steps");
$("morning").onclick = () => call("/demo/morning", {}).then(() => { tab = "manager"; return look(); }).then(draw).catch((e) => note(e.message));
$("panel").onclick = () => call("/demo/panel", {}).then(() => { sessionStorage.setItem("practice", "1"); location.href = "/admin/"; }).catch((e) => note(e.message));
// The same place, as new: everything said and done in this copy is left behind.
$("reset").onclick = async () => {
  if (!confirm("Start again? All chats and repairs in this copy are cleared.")) return;
  const same = (await call("/demo/places")).find((p) => p.name === state.place);
  hangUp(); stopNote(false); clearTimeout(timer); asked++; everyThing = false; picked = null; sessionStorage.removeItem("tour");
  await start(same.id);
  look();
};
$("again").onclick = () => { hangUp(); stopNote(false); clearTimeout(timer); asked++; welcome().catch((e) => note(e.message)); };
document.addEventListener("visibilitychange", () => { if (!document.hidden && state) look(); });
look();
