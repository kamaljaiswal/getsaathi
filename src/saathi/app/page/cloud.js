"use strict";
// The word cloud at the top. A tap on a word shows what somebody writes, and what Asset Saathi does with it.
// Only what is built. [word, colour, size from 1 to 5, what they write, what happens]
const WORDS = [
  ["pump", "thing", 2, "The pump is working again", "Asks what the repair cost, then closes it."],
  ["asset check", "thing", 3, "Is everything still here?", "In the admin panel, you mark each thing as here, moved, not found or damaged, and download the list."],
  ["leak", "wrong", 3, "The geyser is leaking", "Finds who has to repair it. After a yes, they are asked for a day."],
  ["renewal", "paper", 3, "Yes, ask them about the renewal", "The vendor is asked what one more year costs, and the answer comes to you."],
  ["fridge", "thing", 3, "We bought a new fridge", "Asks for what is missing, and adds it to your records after your yes."],
  ["by mistake", "wrong", 2, "Sorry, it does work", "Takes the report back after your yes, and tells the vendor not to come."],
  ["cost", "paper", 3, "What did repairs cost this year?", "Code adds it up, never the AI model. Staff do not see costs."],
  ["breakdown", "wrong", 5, "The generator is not starting", "Checks the warranty and the yearly contract, and finds the right vendor. After a yes, they are asked for a day."],
  ["AC", "thing", 4, "The hall AC is not cooling", "Knows which AC, and who covers it. The vendor hears about it after a yes."],
  ["warranty", "paper", 5, "A photo of the warranty card", "Reads the card and keeps the dates, the parts and what is left out."],
  ["lift", "thing", 4, "When will they come for the lift?", "Tells you the day that the vendor gave."],
  ["no reply", "wrong", 4, "When will they come at last?", "After four hours without a day, the vendor is reminded by itself. If still no day comes, you hear of it and can ask somebody else."],
  ["AMC", "paper", 5, "Nobody writes anything", "30, 7 and 1 days before a yearly contract ends, you are asked if the vendor should be told."],
  ["smoke", "wrong", 4, "There is smoke from the pump", "Warns at once: stop using it, and keep people away. The admin is told too."],
  ["history", "paper", 4, "What has happened to the lift so far?", "Tells its story: when it was bought, every repair and its cover. An admin also hears what it cost."],
  ["printer", "thing", 3, "The printer is jammed again", "If it is reported already, it says so and offers to remind the vendor."],
  ["vendor", "thing", 4, "Kal 11 baje aa jaunga", "Reads the day back to the vendor. After their yes, you know when they come."],
  ["expired", "wrong", 3, "Is the AC still under warranty?", "Looks at the dates. If nothing covers it, you can still ask a vendor, and you are told that they may charge."],
  ["projector", "thing", 2, "Where is the projector?", "Tells you where it is, and what is known about it."],
  ["your rules", "paper", 3, "What do we do when the power fails?", "Answers from the rules and documents that you added, not from what an AI model believes."],
  ["forklift", "thing", 2, "We sold the old forklift", "Takes it off the list after your yes. Its history stays."]];
const FIRST = ["breakdown", "warranty", "no reply", "AMC", "history", "asset check"];      // played once, by itself
let turning = 0;

function showWord([word, colour, , they, then]) {
  for (const b of $("words").children) b.setAttribute("aria-pressed", b.textContent === word);
  $("answer").className = `answer ${colour}`;
  $("answer").replaceChildren(el("p", { className: "they", textContent: colour === "paper" && !/[?]|^Yes/.test(they) ? they : `“${they}”` }), el("p", { textContent: then }));
}

function stopWords() {
  clearInterval(turning);
  $("answer").setAttribute("aria-live", "polite");
}

$("words").replaceChildren(...WORDS.map((w) => el("button", { type: "button", className: `${w[1]} size${w[2]}`, textContent: w[0], onclick: () => { stopWords(); showWord(w); } })));
const wordOf = (name) => WORDS.find((w) => w[0] === name);
showWord(wordOf(FIRST[0]));
if (!matchMedia("(prefers-reduced-motion: reduce)").matches) {
  let at = 0;
  turning = setInterval(() => {
    if (document.hidden || $("words").matches(":hover, :focus-within")) return;
    if (++at >= FIRST.length) return stopWords();
    showWord(wordOf(FIRST[at]));
  }, 4500);
}
