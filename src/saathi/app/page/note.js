"use strict";
// A voice note, as on WhatsApp: press the microphone, speak, send. It goes to our server only, which writes down the words.
const LONGEST_NOTE = 29;  // seconds
let taping = null;        // the one note being recorded

// The button, and the bar that takes the place of the writing line while you speak.
function noteButton(title, sent) {
  const button = document.createElement("button"), bar = document.createElement("div");
  const cancel = document.createElement("button"), says = document.createElement("span"), send = document.createElement("button");
  Object.assign(button, { type: "button", className: "clip mic", hidden: !navigator.mediaDevices });
  button.append(micIcon());
  button.setAttribute("aria-label", `Record a voice note as ${title.toLowerCase()}`);
  button.title = "Voice note";
  bar.className = "taping";
  bar.hidden = true;
  Object.assign(cancel, { type: "button", className: "clip", textContent: "Cancel", onclick: () => stopNote(false) });
  Object.assign(send, { type: "button", textContent: "Send", onclick: () => stopNote(true) });
  send.setAttribute("aria-label", "Send voice note");
  says.setAttribute("role", "timer");
  bar.append(cancel, says, send);
  button.onclick = () => record({ button, bar, says, send, sent });
  return { button, bar };
}

async function record(parts) {
  if (taping || live) return;
  const now = taping = { ...parts, pieces: [], audio: new AudioContext(), stream: null };      // made on the click, or the browser stays silent
  try {
    now.stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true } });
    await now.audio.audioWorklet.addModule("/page/mic.js");
  } catch (e) {
    if (taping === now) await stopNote(false);
    return note("I need your microphone for a voice note. Please allow it, or write instead.");
  }
  if (taping !== now) return now.stream.getTracks().forEach((t) => t.stop());      // reset meanwhile
  const mic = new AudioWorkletNode(now.audio, "mic");
  mic.port.onmessage = (e) => {
    if (taping !== now) return;
    now.pieces.push(new Int16Array(e.data));
    now.bar.style.setProperty("--level", loudness(e.data).toFixed(2));
    const seconds = Math.floor(now.pieces.length / 10);
    now.says.textContent = `Recording 0:${String(seconds).padStart(2, "0")}`;
    if (seconds >= LONGEST_NOTE) stopNote(true);
  };
  now.audio.createMediaStreamSource(now.stream).connect(mic);
  now.says.textContent = "Recording 0:00";
  now.bar.hidden = false;
  now.bar.closest("form").classList.add("recording");
  now.send.focus();
}

async function stopNote(send) {
  const done = taping;
  if (!done) return;
  taping = null;
  if (done.stream) done.stream.getTracks().forEach((t) => t.stop());
  done.audio.close();
  done.bar.hidden = true;
  done.bar.closest("form").classList.remove("recording");
  done.button.focus();
  if (send) await done.sent(wav(done.pieces));
}

function wav(pieces) {
  const size = pieces.reduce((n, p) => n + p.byteLength, 0), head = new DataView(new ArrayBuffer(44));
  const word = (at, text) => [...text].forEach((ch, i) => head.setUint8(at + i, ch.charCodeAt(0)));
  word(0, "RIFF"); head.setUint32(4, 36 + size, true); word(8, "WAVEfmt "); head.setUint32(16, 16, true);
  head.setUint16(20, 1, true); head.setUint16(22, 1, true); head.setUint32(24, 16000, true); head.setUint32(28, 32000, true);
  head.setUint16(32, 2, true); head.setUint16(34, 16, true); word(36, "data"); head.setUint32(40, size, true);
  return new Blob([head, ...pieces], { type: "audio/wav" });
}
