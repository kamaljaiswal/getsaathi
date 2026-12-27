"use strict";
// The middle of the page: which agent, tool, memory or rule worked on each message. Only what the server says it did.
const KINDS = { way: "Channel", code: "Guardrail", auto: "Code", agent: "AI agent", memory: "Memory", tool: "Tool", person: "Person" };
const ROAD = [
  ["way", "A message, a voice note, a photo or a call", "All to one number"],
  ["code", "Who is this, and what may they do?", "Staff, admin or vendor"],
  ["agent", "The right agent takes it", "One for repairs, one for records, one for questions"],
  ["memory", "What do we know already?", "The talk so far, and every asset, paper and repair"],
  ["tool", "The work is prepared", "Read a card, find who pays, write a message"],
  ["person", "Somebody says yes", "Then it is saved and sent"]];
const MAY = { staff: "May report a fault, but never sees costs", manager: "May save assets, see costs and write to vendors", vendor: "Hears only about their own repairs. Code reads the answer, not an agent" };
const AGENTS = {
  service: ["The Service agent takes it", "Its job: faults, vendors and visits", "sarvam-prism picks, sarvam-105b works"],
  records: ["The Records agent takes it", "Its job: assets, papers and contracts", "sarvam-prism picks, sarvam-105b works"],
  general: ["The General agent takes it", "Its job: questions about what is known", "sarvam-prism picks, deepseekv4.1-flash-1214 works"] };
const TOOLS = {
  read_paper: ["tool", "The paper is read", "Product, dates and what is covered", "Sarvam Document AI"],
  complaints_report: ["tool", "A repair is prepared", "Finds the asset, the cover and who has to repair it"],
  complaints_ask: ["tool", "A message to the vendor is written", "With the asset, the place and the fault"],
  complaints_fix: ["tool", "The end of a repair is prepared", "Who did it, and what it cost"],
  complaints_mine: ["memory", "Open repairs are looked up", "Only those this person may see"],
  complaints_cost: ["tool", "The cost is prepared", "It is added to the repair after a yes"],
  complaints_cancel: ["tool", "Taking a report back is prepared", "The vendor is told too, after a yes"],
  assets_register: ["tool", "A new asset is prepared", "With its name, place and tag"],
  assets_card: ["memory", "The asset’s record is opened", "What it is, where it is and who keeps it"],
  assets_list: ["memory", "The list of assets is read", "Everything this place looks after"],
  cover_record: ["tool", "A warranty or contract is prepared", "Dates, parts, and what is left out"],
  cover_check: ["memory", "The cover is looked up", "Warranty first, then the yearly contract"],
  cover_due: ["memory", "End dates are looked up", "What ends soon"],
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
function linesOf(talk, people, calls = [], morning = false) {
  const lines = [], met = new Set();
  const answers = (m) => { const before = talk.filter((x) => x.who === m.who && x.at < m.at).pop(); return before && before.mine; };
  let speaker = null;
  const add = (kind, what, more = "", tech = "") => lines.push({ kind, what, more, tech });
  const left = [...calls];
  const callsBefore = (at) => {
    while (left.length && left[0].at < at) { const c = left.shift(); speaker = c.key; lines.push(...callLines(people.find((p) => p.key === c.key).name)); }
  };
  for (const m of talk) {
    callsBefore(m.at);
    const who = people.find((p) => p.key === m.who);
    if (!who) continue;
    if (!m.mine) {
      if (!speaker && morning) { add("auto", "Every morning, dates are checked", "Cover that ends and service that is due: the admin hears of it", "cover: due, upkeep"); speaker = m.who; }
      else if (m.who !== speaker && !answers(m)) add("way", `${who.name} is told`, "In their own chat and language", "outbox, mayura:v1");
      continue;
    }
    speaker = m.who;
    if (isTap(m, talk)) {
      add("person", isYes(m) ? `${who.name} says yes` : `${who.name} answers “${m.text}”`, isYes(m) ? "Only now is it saved and sent" : "Without a yes nothing is saved or sent");
      continue;
    }
    add("way", `${who.name} sends ${m.photo ? "a photo" : m.heard ? "a voice note" : "a message"}`, met.has(m.who) ? "" : "To the one number of Asset Saathi");
    if (m.heard) add("tool", "The voice becomes words", "In the language that was spoken", "saaras:v4");
    if (!met.has(m.who)) add("code", `Who is this? ${who.name}`, MAY[who.role], `role: ${who.role}`);
    met.add(m.who);
    if (m.waiting) { add("way", "Working on it", "This takes a few seconds"); lines[lines.length - 1].busy = true; continue; }
    if (!m.did) continue;
    if (!m.did.agents.length && !m.did.tools.length && who.role !== "vendor") add("auto", "It answers the open question", "Code reads it, so no agent is needed");
    for (const a of new Set(m.did.agents)) if (AGENTS[a]) add("agent", ...AGENTS[a]);
    const tools = [...new Set(m.did.tools)];
    if (tools.some((t) => KNOWS[t])) add("memory", "Which asset do they mean?", "Found from the talk so far and the records", "last 20 messages, asset records");
    for (const t of tools) lines.push(toolLine(t));
    lines[lines.length - 1].ms = m.did.ms;
  }
  callsBefore("\uffff");
  return lines;
}

function callLines(name) {
  return [
    { kind: "way", what: "A call comes in", more: "Not WhatsApp: both sides can talk", tech: "Sarvam voice agent" },
    { kind: "code", what: `Who is calling? ${name}`, more: "Known from where the call began, never from what is said", tech: "a signed pass for this one caller" },
    { kind: "agent", what: "The voice agent listens and answers", more: "It has only a few narrow tools", tech: "Sarvam voice agent" },
    { kind: "memory", what: "It looks in the same records", more: "What was settled in the chat is known here too", tech: "repair records" }];
}

let deep = false, drawnLines = "";
function drawInside(lines) {
  const list = lines.length ? lines : ROAD.map(([kind, what, more]) => ({ kind, what, more }));
  const now = JSON.stringify([list, deep]);
  if (now === drawnLines) return;                      // or a reader's place in it would jump
  drawnLines = now;
  const box = $("inside");
  box.replaceChildren(el("ol", {}, ...list.map((l) => el("li", { className: l.busy ? "busy" : "" }, el("b", { className: `kind ${l.kind}`, textContent: KINDS[l.kind] }),
    el("div", {}, el("strong", { textContent: l.what }), l.more && el("span", { textContent: l.more }),
      deep && l.tech ? el("code", { textContent: l.ms ? `${l.tech}, ${(l.ms / 1000).toFixed(1)} s` : l.tech }) : null)))));
  box.scrollTop = lines.length ? box.scrollHeight : 0;
}
