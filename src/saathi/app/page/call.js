"use strict";
// Talking to Saathi from the page. Sound goes to our server only; it knows who you are from the chat you press it in.
let live = null;          // the one call: { socket, audio, stream, ... }
let canCall = false;
let asking = 0;           // the newest try to ring: an older one, still waiting for the microphone, gives up
fetch("/demo/voice").then((r) => r.json()).then((got) => { canCall = got.on && !!navigator.mediaDevices; document.querySelectorAll(".call").forEach((b) => { b.hidden = !canCall; }); document.dispatchEvent(new Event("calling")); }).catch(() => {});

// The microphone, drawn here: the page loads nothing from anywhere else.
function micIcon() {
  const NS = "http://www.w3.org/2000/svg", svg = document.createElementNS(NS, "svg"), path = document.createElementNS(NS, "path");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  path.setAttribute("d", ["M9,6 a3,3,0,0,1,6,0 v6 a3,3,0,0,1,-6,0 z", "M5.5,11.5 a6.5,6.5,0,0,0,13,0", "M12,18 v3", "M8.5,21 h7"].join(" "));
  svg.append(path);
  return svg;
}

const label = (button, text) => button.replaceChildren(micIcon(), text);

// Who is speaking, seen at a glance. It follows the real sound, yours and Saathi's.
function voiceMeter() {
  const meter = document.createElement("div"), mic = document.createElement("span"), bars = document.createElement("span"), says = document.createElement("span");
  meter.className = "voice";
  mic.className = "orb";
  mic.append(micIcon());
  bars.className = "bars";
  bars.setAttribute("aria-hidden", "true");
  for (let i = 0; i < 5; i++) bars.append(document.createElement("i"));
  meter.append(mic, bars, says);
  return meter;
}

function meterSays(call, state) {
  if (call.meter.dataset.state === state) return;
  call.meter.dataset.state = state;
  call.meter.lastChild.textContent = { waiting: "Calling…", listening: "Listening to you", speaking: "Asset Saathi is speaking" }[state];
}

function loudness(data) {
  const heard = new Int16Array(data, 0, data.byteLength >> 1);
  let sum = 0;
  for (const v of heard) sum += (v / 0x8000) ** 2;
  return Math.min(1, Math.sqrt(sum / (heard.length || 1)) * 6);
}

function callButton(who, title) {
  const panel = document.createElement("div"), button = document.createElement("button");
  panel.className = "oncall";
  panel.hidden = true;
  panel.setAttribute("aria-live", "polite");
  Object.assign(button, { type: "button", className: "call", hidden: !canCall });
  label(button, "Call");
  button.setAttribute("aria-label", `Call Asset Saathi as ${title}`);
  button.onclick = async () => { if (live && live.button === button) hangUp(); else if (await ready()) ring(who(), button, panel); };
  const close = crossButton("Close the call and go back to the chat", () => { leaveCall(panel); button.focus(); });
  return { button, panel, close };
}

function crossButton(title, onclick) {
  const cross = document.createElement("button");
  Object.assign(cross, { type: "button", className: "cross", textContent: "\u00d7", title, onclick });
  cross.setAttribute("aria-label", title);
  return cross;
}

// Out of the call at any moment, also while it rings or an example plays.
function leaveCall(panel) {
  if (!live || live.panel === panel) hangUp();
  panel.hidden = true;
  panel.closest(".chat").classList.remove("calling");
  document.dispatchEvent(new Event("leftcall"));
}

// Who is on the other end.
function callee() {
  const face = document.createElement("div"), mark = document.createElement("img"), name = document.createElement("strong");
  face.className = "callee";
  Object.assign(mark, { src: "/page/mark.svg", alt: "" });
  name.textContent = "Asset Saathi";
  face.append(mark, name);
  return face;
}

function line(panel, text, className = "") {
  const p = document.createElement("p");
  p.className = className || (text.startsWith("You: ") ? "msg mine" : "msg");
  p.textContent = text.replace(/^(You|Saathi): /, "");
  panel.append(p);
  panel.scrollTop = panel.scrollHeight;
}

function hangUp(why) {
  asking++;
  const call = live;
  if (!call) return;
  live = null;
  call.socket.close();
  call.stream.getTracks().forEach((t) => t.stop());
  call.audio.close();
  label(call.button, "Call");
  call.meter.remove();
  call.button.classList.remove("live");
  line(call.panel, why || "The call has ended.", "state");
  backToChat(call.panel);
  document.dispatchEvent(new CustomEvent("hungup", { detail: Boolean(call.answered) }));
}

// A call has the whole chat to itself, until you go back.
function backToChat(panel) {
  const back = document.createElement("button");
  Object.assign(back, { type: "button", className: "back", textContent: "Back to chat",
    onclick: () => leaveCall(panel) });
  panel.append(back);
  panel.scrollTop = panel.scrollHeight;
}

async function ring(who, button, panel) {
  hangUp();
  document.dispatchEvent(new Event("leftcall"));       // a real call ends the example
  const mine = asking;
  panel.replaceChildren();
  panel.hidden = false;
  panel.closest(".chat").classList.add("calling");
  const audio = new AudioContext();             // made on the click, or the browser stays silent
  let stream;
  try {
    stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true } });
    await audio.audioWorklet.addModule("/page/mic.js");
  } catch (e) {
    if (stream) stream.getTracks().forEach((t) => t.stop());
    audio.close();
    if (mine !== asking) return;
    line(panel, "I need your microphone to talk. Please allow it, or write instead.", "state");
    return backToChat(panel);
  }
  if (mine !== asking) { stream.getTracks().forEach((t) => t.stop()); return void audio.close(); }
  const socket = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/demo/call?who=${encodeURIComponent(who)}`);
  socket.binaryType = "arraybuffer";
  const call = live = { who, socket, audio, stream, button, panel, rate: 16000, next: 0, playing: new Set() };
  label(button, "End call");
  button.classList.add("live");
  call.meter = voiceMeter();
  panel.append(callee(), call.meter);
  meterSays(call, "waiting");
  document.dispatchEvent(new Event("calling"));
  socket.onmessage = (m) => {
    if (live !== call) return;
    if (typeof m.data !== "string") return play(call, m.data);
    const got = JSON.parse(m.data);
    if (got.sorry) return hangUp(got.sorry);
    if (got.ready) {
      const mic = new AudioWorkletNode(audio, "mic");
      mic.port.onmessage = (e) => {
        call.meter.style.setProperty("--level", loudness(e.data).toFixed(2));
        if (socket.readyState === WebSocket.OPEN) socket.send(e.data);
      };
      audio.createMediaStreamSource(stream).connect(mic);
      meterSays(call, "listening");
      line(panel, "Connected. Speak now.", "state");
    }
    if (got.rate) call.rate = got.rate;
    if (got.stop) { call.playing.forEach((s) => s.stop()); call.next = 0; meterSays(call, "listening"); }
    if (got.text && got.role === "user") call.answered = true;      // they talked, not only rang
    if (got.text) line(panel, `${got.role === "user" ? "You" : "Saathi"}: ${got.text}`);
  };
  socket.onclose = () => { if (live === call) hangUp(); };
}

function play(call, data) {
  const heard = new Int16Array(data, 0, data.byteLength >> 1);
  if (!heard.length) return;
  const sound = call.audio.createBuffer(1, heard.length, call.rate);
  sound.getChannelData(0).set(Float32Array.from(heard, (v) => v / 0x8000));
  const source = call.audio.createBufferSource();
  source.buffer = sound;
  source.connect(call.audio.destination);
  call.next = Math.max(call.next, call.audio.currentTime + 0.05);
  source.start(call.next);
  call.next += sound.duration;
  call.playing.add(source);
  meterSays(call, "speaking");
  source.onended = () => { call.playing.delete(source); if (!call.playing.size) meterSays(call, "listening"); };
}
