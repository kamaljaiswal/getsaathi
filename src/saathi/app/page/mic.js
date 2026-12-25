// Runs beside the page: turns the microphone's sound into 16 kHz, 16 bit, in pieces of a tenth of a second.
class Mic extends AudioWorkletProcessor {
  constructor() { super(); this.at = 0; this.piece = []; }
  process(inputs) {
    const heard = inputs[0][0];
    if (!heard) return true;
    const step = sampleRate / 16000;
    for (; this.at < heard.length; this.at += step) {
      const v = Math.max(-1, Math.min(1, heard[Math.floor(this.at)]));
      this.piece.push(v * 0x7fff);
    }
    this.at -= heard.length;
    if (this.piece.length >= 1600) {
      const sound = Int16Array.from(this.piece);
      this.piece = [];
      this.port.postMessage(sound.buffer, [sound.buffer]);
    }
    return true;
  }
}
registerProcessor("mic", Mic);
