"use strict";
// The whole way a repair goes, so that three chats read as one story.
const STEPS = ["Reported", "Vendor told", "Visit booked", "Repaired", "Closed"];
const DONE = { open: 0, told: 1, refused: 1, visit: 2, fixed: 3, closed: 4 };      // the last step reached

function nextMove(r) {
  const vendor = r.vendor || "the vendor";
  return { open: "Next: the manager finds somebody to repair it", told: `Next: ${vendor} names a day`, refused: `${vendor} cannot do it. Next: the manager picks another`,
    visit: `Next: ${vendor} repairs it and says it is done`, fixed: "Next: the manager confirms and closes it", closed: "Done" }[r.status] || "";
}

function steps(r) {
  const reached = r ? DONE[r.status] : -1;
  const labels = r ? [`${r.by} reported`, r.vendor && reached >= 1 ? `${r.vendor} told` : STEPS[1], r.visit || STEPS[2], STEPS[3], STEPS[4]]
    : ["Somebody says what is broken", "Saathi checks cover, tells the vendor", "Vendor names a day", "Vendor says it is done", "Manager closes it"];
  return el("ol", { className: "steps" }, ...labels.map((text, i) => el("li", { className: i <= reached ? "done" : i === reached + 1 && r ? "next" : "", textContent: text })));
}

function drawJourney(repairs) {
  const row = (r) => el("div", { className: "repair" }, el("p", {}, el("b", { textContent: r.name }), `: ${r.problem}`, el("span", { textContent: nextMove(r) })), steps(r));
  $("journey").replaceChildren(el("h2", { textContent: repairs.length ? "Repairs, start to finish" : "How a repair goes" }),
    ...(repairs.length ? repairs.map(row) : [steps(null)]));
}
