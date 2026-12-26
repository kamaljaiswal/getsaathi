"use strict";
// A guided story through the life of one thing. The steps are in the place's own sample file.
let picked = null;         // the step a visitor chose, until it is done
const opened = () => JSON.parse(sessionStorage.getItem("tour") || "[]");      // pages of the panel they went to

function tourDone(step) {
  return step.page ? opened().includes(`${state.place}:${step.page}`) : state.talk.some((m) => m.mine && m.who === step.who && m.text === step.say);
}

function drawTour() {
  const steps = state.tour || [];
  $("tour").hidden = !steps.length;
  if (!steps.length) return;
  const done = steps.map(tourDone), next = done.indexOf(false);
  if (picked !== null && done[picked] && picked !== next - 1) picked = null;
  const at = picked !== null ? picked : next < 0 ? steps.length - 1 : next > 0 && waits(steps[next - 1]) ? next - 1 : next;
  const step = steps[at], who = state.people.find((p) => p.key === step.who);
  const go = step.page ? el("button", { type: "button", textContent: "Open it in the admin panel", onclick: () => openPage(step.page) })
    : done[at] ? null : el("button", { type: "button", textContent: `Write it as ${who.name}`, onclick: () => write(step) });
  $("tour").replaceChildren(el("h2", { textContent: "The life of one asset, step by step" }),
    el("ol", {}, ...steps.map((s, i) => {
      const b = el("button", { type: "button", textContent: s.stage, className: done[i] ? "done" : "", onclick: () => { picked = i; drawTour(); } });
      if (i === at) b.setAttribute("aria-current", "step");
      return el("li", {}, b);
    })),
    el("div", { className: "step" }, el("p", {}, step.say ? el("b", { textContent: `${who.name}: “${step.say}”` }) : null, el("span", { textContent: step.then })), go));
}

// Its question is still open: stay with it until somebody has answered.
function waits(step) {
  const last = step.who && state.talk.filter((m) => m.who === step.who).pop();
  return Boolean(last && (last.waiting || !last.mine && last.buttons && last.buttons.length));
}

function write(step) {
  const role = state.people.find((p) => p.key === step.who).role, part = chats[role];
  part.key = step.who; part.pick.value = step.who; part.input.value = step.say; tab = role;
  draw();
  part.input.focus();
}

function openPage(page) {
  sessionStorage.setItem("tour", JSON.stringify([...opened(), `${state.place}:${page}`]));
  call("/demo/panel", {}).then(() => { sessionStorage.setItem("practice", "1"); location.href = `/admin/${page}/`; }).catch((e) => note(e.message));
}
