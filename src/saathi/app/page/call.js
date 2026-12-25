"use strict";
// Talking to Saathi from the page. Sound goes to our server only; it knows who you are from the chat you press it in.
let live = null;          // the one call: { socket, audio, stream, ... }
let canCall = false;
fetch("/demo/voice").then((r) => r.json()).then((got) => { canCall = got.on && !!navigator.mediaDevices; document.querySelectorAll(".call").forEach((b) => { b.hidden = !canCall; }); }).catch(() => {});

function callButton(who, title) {
  const panel = document.createElement("div"), button = document.createElement("button");
  panel.className = "oncall";
  panel.hidden = true;
  panel.setAttribute("aria-live", "polite");
  Object.assign(button, { type: "button", className: "call", textContent: "Call", hidden: !canCall });
  button.setAttribute("aria-label", `Call Saathi as ${title.toLowerCase()}`);
  button.onclick = () => (live && live.button === button ? hangUp() : ring(who(), button, panel));
  return { button, panel };
}

function line(panel, text, className = "") {
  const p = document.createElement("p");
  p.className = className;
  p.textContent = text;
  panel.append(p);
  panel.scrollTop = panel.scrollHeight;
}

function hangUp(why) {
  const call = live;
  if (!call) return;
  live = null;
  call.socket.close();
  call.stream.getTracks().forEach((t) => t.stop());
  call.audio.close();
  call.button.textContent = "Call";
  call.button.classList.remove("live");
  line(call.panel, why || "The call has ended.", "state");
}

async function ring(who, button, panel) {
  hangUp();
  panel.replaceChildren();
  panel.hidden = false;
  const audio = new AudioContext();             // made on the click, or the browser stays silent
  let stream;
  try {
    stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true } });
    await audio.audioWorklet.addModule("/page/mic.js");
  } catch (e) {
    if (stream) stream.getTracks().forEach((t) => t.stop());
    audio.close();
    return line(panel, "I need your microphone to talk. Please allow it, or write instead.", "state");
  }
  const socket = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/demo/call?who=${encodeURIComponent(who)}`);
  socket.binaryType = "arraybuffer";
  const call = live = { socket, audio, stream, button, panel, rate: 16000, next: 0, playing: new Set() };
  button.textContent = "End call";
  button.classList.add("live");
  line(panel, "Calling Saathi…", "state");
  socket.onmessage = (m) => {
    if (live !== call) return;
    if (typeof m.data !== "string") return play(call, m.data);
    const got = JSON.parse(m.data);
    if (got.sorry) return hangUp(got.sorry);
    if (got.ready) {
      const mic = new AudioWorkletNode(audio, "mic");
      mic.port.onmessage = (e) => { if (socket.readyState === WebSocket.OPEN) socket.send(e.data); };
      audio.createMediaStreamSource(stream).connect(mic);
      line(panel, "Connected. Speak now.", "state");
    }
    if (got.rate) call.rate = got.rate;
    if (got.stop) { call.playing.forEach((s) => s.stop()); call.next = 0; }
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
  source.onended = () => call.playing.delete(source);
}
