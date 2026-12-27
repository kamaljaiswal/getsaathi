"use strict";
// A situation without a chat: the admin asks for the weekly report, and a managed agent makes it while our code watches over it.
let report = null, reportsOn = true, reportTimer = 0;
const isReport = () => sceneNow().moves.some((m) => m.report);

async function lookReport() {
  clearTimeout(reportTimer);
  if (!isReport() || !state) return;
  try { const got = await call("/demo/report"); report = got.report; reportsOn = got.on; } catch { /* the next look tries again */ }
  draw();
  if (report && report.state === "making") reportTimer = setTimeout(lookReport, document.hidden ? 8000 : 2500);
}

async function askReport() {
  if (!await ready()) return;
  await act(() => call("/demo/report", {}));
  await lookReport();
}

function reportNow(s) {
  if (!reportsOn) return { tell: "Reports are resting here just now. Please pick another situation." };
  if (!report) return { tell: s.moves[0].tell };
  if (report.state === "making") return { tell: "It is being made, and takes a minute or two. You need not wait: pick another situation, and come back." };
  if (report.state === "failed") return { tell: "It did not pass our checks, so it is not shown. You can ask for it once more." };
  return { tell: s.end, over: true };
}

const TELLS = { making: "Being made", ready: "Ready to review", failed: "Not made" };
const row = (k, v) => el("div", {}, el("dt", { textContent: k }), el("dd", { textContent: v }));
const headOf = (letter, what, more) => el("header", { className: "owner" }, el("span", { className: "face letter", textContent: letter, ariaHidden: "true" }), el("div", {}, el("strong", { textContent: what }), el("small", { textContent: more })));

function drawReport() {
  const s = sceneNow(), me = place.people.find((p) => p.key === s.left), doing = busy || report && report.state === "making", t = report && report.totals;
  const now = JSON.stringify([place.id, report, doing, reportsOn]);
  if ($("left").dataset.drawn === now) return;
  $("left").dataset.drawn = now;
  const link = (text, more, cls) => el("a", { className: cls, textContent: text, href: `/demo/report/${report.id}/pdf${more ? "?download=true" : ""}`, ...(more ? { download: "" } : { target: "_blank", rel: "noopener" }) });
  $("left").replaceChildren(headOf(me.name[0], me.name, "In the admin panel, on the Reports page"),
    el("div", { className: "record papers" }, el("h3", { textContent: "Weekly report" }), el("p", { textContent: "One or two pages, in the colours and with the logo of the place." }),
      el("button", { type: "button", className: `pill dark${report || doing ? "" : " glow"}`, disabled: Boolean(doing || !reportsOn), textContent: report && !doing ? "Make it again" : "Make weekly report", onclick: askReport }),
      report && el("div", { className: "made" }, el("b", { className: `state ${report.state}`, textContent: TELLS[report.state] }), el("strong", { textContent: report.week }),
        report.state === "ready" && el("small", { textContent: `Made in ${report.seconds} seconds` }),
        report.state === "ready" && el("div", { className: "links" }, link("View", false, "pill dark"), link("Download", true, "pill line")))));
  $("right").replaceChildren(headOf("1", "The figures", "Counted by our code, before the agent starts"),
    el("div", { className: "record" }, el("h3", { textContent: t ? "What our code counted" : "Nothing counted yet" }), el("p", { textContent: t ? report.week : "Code counts first. The agent gets the results and writes the words." }),
      t && el("dl", {}, row("Reported", t.reported), row("Fixed", t.fixed), row("Still open", t.still_open), row("Spent on repairs", `Rs ${t.spent.toLocaleString("en-IN")}`))));
}

// The harness around the managed agent, as far as it has come.
function reportLines() {
  if (!report) return [];
  const who = place.people.find((p) => p.key === sceneNow().left).name, t = report.totals, making = report.state === "making", lines = [];
  const add = (kind, what, more, tech) => lines.push({ kind, what, more, tech });
  add("person", `${who} asks for the report`, "It can also start by itself every Monday", "POST /demo/report");
  add("code", "May they have it?", "Only an admin, because it shows costs. A few a day", "role: manager");
  add("auto", "Our code counts the week", `${t.reported} reported, ${t.fixed} fixed, ${t.still_open} open`, "reports/figures.py");
  add("way", "Two files go to the agent", "The figures, and the brand of the place. No list of people, no phone numbers", "figures.json, brand.json");
  add("agent", "The Report agent works at Sarvam", "In a closed computer of its own, with one skill and our template. It writes only the words", "Sarvam Managed Agents, deepseekv4.1-flash-1017");
  if (making && report.tries < 2) { lines[lines.length - 1].busy = true; return lines; }
  if (report.tries > 1) {
    add("code", "A try did not pass", "So nobody saw it, and it is made again", `try ${report.tries} of 3`);
    if (making) { lines[lines.length - 1].busy = true; return lines; }
  }
  add("code", report.state === "ready" ? "The finished PDF is checked" : "It did not pass the checks", report.state === "ready" ? "Each number in it has to be one that our code gave" : "So it is not shown", "reports/rules.py");
  if (report.state === "ready") add("person", `${who} reviews it`, "It is shown in the panel, and sent to nobody", "Reports page");
  return lines;
}
