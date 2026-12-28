"use strict";
// The middle of the page: which agent, tool, memory or rule worked on each message. Only what the server says it did.
const KINDS = { way: "Channel", code: "Guardrail", auto: "Code", agent: "AI agent", memory: "Memory", tool: "Tool", person: "Person" };
const ROAD = [                   // before anything has happened
  "Somebody writes, sends a photo or calls",
  "It finds the asset, and who has to repair it",
  "It asks before it does anything",
  "After a yes, it is saved and the right person is told"];
const MAY = { staff: "May report a fault, but never sees costs", manager: "May save assets, see costs and write to vendors", vendor: "Hears only about their own repairs. Code reads the answer, not an agent" };
const AGENTS = {
  service: ["The Service agent takes it", "Its job: faults, vendors and visits", "sarvam-prism picks, sarvam-105b works"],
  records: ["The Records agent takes it", "Its job: assets, papers and contracts", "sarvam-prism picks, sarvam-105b works"],
  general: ["The General agent takes it", "Its job: questions about what is known", "sarvam-prism picks, deepseekv4.1-flash-1214 works"] };
const TOOLS = {
  read_paper: ["tool", "The paper is read", "Product, dates and what is covered", "Sarvam Document AI"],
  complaints_report: ["tool", "A repair is prepared", "Finds the asset, the cover and who has to repair it"],
  complaints_ask: ["tool", "A message to the vendor is written", "With the asset, its model and the fault"],
  complaints_fix: ["tool", "The end of a repair is prepared", "Who did it, and what it cost"],
  complaints_mine: ["memory", "Open repairs are looked up", "Only those this person may see"],
  complaints_cost: ["tool", "The cost is prepared", "It is added to the repair after a yes"],
  complaints_cancel: ["tool", "Taking a report back is prepared", "The vendor is told too, after a yes"],
  assets_register: ["tool", "A new asset is prepared", "It gets an ID of its own"],
  assets_card: ["memory", "The asset’s record is opened", "What it is, where it is and who keeps it"],
  assets_list: ["memory", "The list of assets is read", "Everything this place looks after"],
  cover_record: ["tool", "A warranty or contract is prepared", "Dates, parts, and what is left out"],
  cover_check: ["memory", "The cover is looked up", "Warranty first, then the yearly contract"],
  cover_due: ["memory", "End dates are looked up", "What ends soon"],
  upkeep_due: ["memory", "Regular service is looked up", "What is overdue, and what comes next"],
  cover_renew: ["tool", "A renewal is prepared", "The vendor is asked for a price, after a yes"],
  guidance_search: ["memory", "The place’s own rules are searched", "What the admin wrote for everybody"] };
const KNOWS = { complaints_report: true, complaints_ask: true, cover_record: true };      // these look into the records first
const isYes = (m) => /^yes\b/i.test(m.text || "");

function toolLine(name) {
  const [kind, what, more, tech] = TOOLS[name] || ["tool", name.replace(/_/g, " "), ""];
  return { kind, what, more, tech: tech || name };
}

// A tap on Yes is kept as a word of its own: it answers the question just before it.
function isTap(m, talk) {
  const before = talk.filter((x) => x.who === m.who && x.at < m.at).pop();
  return Boolean(m.mine && !m.photo && before && !before.mine && (before.buttons || []).some((b) => [b.title, b.id.split(":")[0]].some((w) => w.toLowerCase() === m.text.toLowerCase())));
}

// `calls`: a call leaves no message of its own, so what follows it is told after it. `morning`: here the day itself begins the talk.
function linesOf(talk, people, calls = [], morning = false, skips = [], things = []) {
  const lines = [], met = new Set();
  const answers = (m) => { const before = talk.filter((x) => x.who === m.who && x.at < m.at).pop(); return before && before.mine; };
  let speaker = null;
  // `plain`: this begins a step, and says it in one line. What follows without one are its details.
  const add = (kind, what, more = "", tech = "", plain = "") => lines.push({ kind, what, more, tech, plain });
  const left = [...calls], hours = [...skips];
  const callsBefore = (at) => {
    while (left.length && left[0].at < at) { const c = left.shift(); speaker = c.key; lines.push(...callLines(people.find((p) => p.key === c.key).name)); }
  };
  for (const m of talk) {
    callsBefore(m.at);
    if (hours.length && m.at > hours[0].at) {
      add("auto", "The hours are counted", hours.length === skips.length ? "No day has come, so the vendor is reminded once" : "Still no day, so the admin hears of it and decides", "complaints: chase", hours.length === skips.length ? "Nobody answered, so it reminds the vendor by itself" : "Still no day, so the admin is asked what to do");
      hours.shift(); speaker = "nobody";
    }
    const who = people.find((p) => p.key === m.who);
    if (!who) continue;
    if (!m.mine) {
      if (!speaker && morning) { add("auto", "Every morning, dates are checked", "Cover that ends and service that is due: the admin hears of it", "cover: due, upkeep", "It is morning, and the dates are checked"); speaker = m.who; }
      else if (m.who !== speaker && !answers(m)) add("way", `${who.name} is told`, "In their own chat and language", "outbox, mayura:v1", `${who.name} is told${m.english && !m.text.endsWith(m.english) ? ", in their own language" : ""}`);
      continue;
    }
    speaker = m.who;
    if (isTap(m, talk)) {
      add("person", isYes(m) ? `${who.name} says yes` : `${who.name} answers “${m.text}”`, isYes(m) ? "Only now is it saved and sent" : "Without a yes nothing is saved or sent", "", isYes(m) ? `${who.name} says yes` : `${who.name} answers “${m.text}”`);
      continue;
    }
    add("way", `${who.name} sends ${m.photo ? "a photo" : m.heard ? "a voice note" : "a message"}`, met.has(m.who) ? "" : "To the one number of Asset Saathi", "", `${who.name} sends ${m.photo ? "a photo" : m.heard ? "a voice note" : "a message"}`);
    if (m.heard) add("tool", "The voice becomes words", "In the language that was spoken", "saaras:v4");
    if (!met.has(m.who)) add("code", `Who is this? ${who.name}`, MAY[who.role], `role: ${who.role}`);
    met.add(m.who);
    if (m.waiting) { add("way", "Working on it", "This takes a few seconds", "", "Working on it"); lines[lines.length - 1].busy = true; continue; }
    if (!m.did) continue;
    const from = lines.length;
    if (!m.did.agents.length && !m.did.tools.length && who.role !== "vendor") add("auto", "It answers the open question", "Code reads it, so no agent is needed");
    for (const a of new Set(m.did.agents)) if (AGENTS[a]) add("agent", ...AGENTS[a]);
    const tools = [...new Set(m.did.tools)];
    if (tools.some((t) => KNOWS[t])) add("memory", "Which asset do they mean?", "Found from the talk so far and the records", "last 20 messages, asset records");
    for (const t of tools) lines.push(toolLine(t));
    if (lines.length > from) lines[from].plain = inShort(m, talk, tools, things);
    lines[lines.length - 1].ms = m.did.ms;
  }
  callsBefore("\uffff");
  return lines;
}

// What came of a message, in one line: the asset and its cover, if the reply names one that is on record.
function inShort(m, talk, tools, things) {
  const reply = talk.find((x) => x.who === m.who && x.at > m.at && !x.mine), said = reply ? `${reply.english || ""} ${reply.text}` : "";
  const thing = things.filter((t) => said.includes(t.name)).sort((a, b) => b.name.length - a.name.length)[0];
  if (thing && tools.some((t) => ["complaints_report", "complaints_ask", "cover_check"].includes(t))) return `Found: ${thing.name}, ${thing.cover ? `covered by ${thing.cover}` : "with no warranty or AMC"}`;
  const last = [...tools].reverse().find((t) => TOOLS[t]);
  return last ? TOOLS[last][1] : m.did.agents.length ? "An agent answers" : "It understands the answer";
}

function callLines(name) {
  return [
    { kind: "way", plain: `${name} calls, and is known at once`, what: "A call comes in", more: "Not WhatsApp: both sides can talk", tech: "Sarvam voice agent" },
    { kind: "code", what: `Who is calling? ${name}`, more: "Known from where the call began, never from what is said", tech: "a signed pass for this one caller" },
    { kind: "agent", what: "The voice agent listens and answers", more: "It has only a few narrow tools", tech: "Sarvam voice agent" },
    { kind: "memory", what: "It looks in the same records", more: "What was settled in the chat is known here too", tech: "repair records" }];
}

let deep = false, drawnLines = "";
// Steps in plain words. A tap opens one: which part did it, and with what.
function drawInside(lines, each = false) {
  const now = JSON.stringify([place.id, scene, lines, deep]);
  if (now === drawnLines) return;                      // or a reader's place in it would jump
  drawnLines = now;
  const box = $("inside"), open = new Set([...box.querySelectorAll("details[open]")].map((d) => d.dataset.step)), steps = [];
  for (const l of lines) if (l.plain || each || !steps.length) steps.push([l]); else steps[steps.length - 1].push(l);
  if (!steps.length) return box.replaceChildren(el("ol", { className: "steps" }, ...ROAD.map((text) => el("li", {}, el("span", { className: "plain", textContent: text })))));
  box.replaceChildren(el("ol", { className: "steps on" }, ...steps.map((step, i) => {
    const d = el("details", {}, el("summary", { className: "plain", textContent: step[0].plain || step[0].what }), el("ul", {}, ...step.map(detail)));
    d.dataset.step = `${i} ${step[0].what}`;
    d.open = deep || open.has(d.dataset.step);
    return el("li", { className: step.some((l) => l.busy) ? "busy" : "" }, d);
  })));
  box.scrollTop = box.scrollHeight;
}

const detail = (l) => el("li", {}, el("b", { className: `kind ${l.kind}`, textContent: KINDS[l.kind] }),
  el("div", {}, el("strong", { textContent: l.what }), l.more && el("span", { textContent: l.more }),
    l.tech ? el("code", { textContent: l.ms ? `${l.tech}, ${(l.ms / 1000).toFixed(1)} s` : l.tech }) : null));
