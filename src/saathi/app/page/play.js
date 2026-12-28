"use strict";
// Getting into the simulation, and on a phone: one screen at a time, with what to do always above it.
const SMALL = matchMedia("(max-width: 1000px)");
const SIDES = ["left", "middle", "right"];
let shownSide = "left", picking = false;
const seen = { left: 0, right: 0 };      // how many messages of each chat were in view, to mark what is new
const opened = () => document.body.classList.contains("playing");

function showSide(side) {
  shownSide = side;
  $("play").dataset.show = side;
  drawTabs();
}

function drawTabs() {
  if (!place) return;
  const count = (side) => chats[side] && state ? state.talk.filter((m) => m.who === chats[side].key).length : 0;
  if (!SMALL.matches) shownSide = "left";
  if (count(shownSide)) seen[shownSide] = count(shownSide);
  const nameOf = { left: chats.left ? place.people.find((p) => p.key === chats.left.key).name : "Report", middle: "Harness",
    right: chats.right ? place.people.find((p) => p.key === chats.right.key).name : isReport() ? "Figures" : "Record" };
  $("tabs").replaceChildren(...SIDES.map((side) => {
    const news = side !== shownSide && count(side) > (seen[side] || 0);
    const b = el("button", { type: "button", onclick: () => { showSide(side); } }, nameOf[side], news && el("i", { className: "news", title: "New" }));
    if (news) b.setAttribute("aria-label", `${nameOf[side]}, new message`);
    b.setAttribute("aria-pressed", side === shownSide);
    return b;
  }));
}

function openPlay() {
  if (!SMALL.matches) {
    $("play").scrollIntoView({ block: "start" });
    const first = document.querySelector(".offer button:not(.cross, .again)");
    if (first) first.focus({ preventScroll: true });
    return;
  }
  if (opened()) return;
  document.body.classList.add("playing");
  for (const part of document.body.children) if (part.id !== "play" && part.id !== "note") part.inert = true;
  history.pushState({ playing: true }, "");            // the phone's own back button leaves it too
  showSide(shownSide);
  $("leave").focus({ preventScroll: true });
}

function shutPlay() {
  if (!opened()) return;
  document.body.classList.remove("playing");
  for (const part of document.body.children) part.inert = false;
  pickMore(false);
  $("start").focus({ preventScroll: true });
}

const leavePlay = () => { if (history.state && history.state.playing) history.back(); else shutPlay(); };

function pickMore(yes) {
  picking = yes;
  $("picker").classList.toggle("open", yes);
  $("play").classList.toggle("picking", yes);
  $("more").setAttribute("aria-expanded", yes);
  $("more").textContent = yes ? "Close" : "More situations";
}

if (history.state && history.state.playing) history.replaceState(null, "");
addEventListener("popstate", shutPlay);
addEventListener("keydown", (e) => { if (e.key === "Escape" && opened()) leavePlay(); });
SMALL.addEventListener("change", () => { if (!SMALL.matches && opened()) leavePlay(); if (place) draw(); });
$("start").onclick = openPlay;
$("leave").onclick = leavePlay;
$("more").onclick = () => pickMore(!picking);
