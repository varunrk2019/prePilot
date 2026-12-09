// Decides when you have finished answering, from the microphone level alone (no network, no AI).
// Used by voice mode so you do not have to tap Stop.

// Loudness of one chunk of 16-bit samples, 0 (silence) to 1 (full scale).
export function level(int16) {
  if (!int16 || !int16.length) return 0;
  let sum = 0;
  for (let i = 0; i < int16.length; i++) {
    const v = int16[i] / 32768;
    sum += v * v;
  }
  return Math.sqrt(sum / int16.length);
}

export const DEFAULT_VAD = { threshold: 0.012, silenceMs: 2200, minSpeechMs: 1200, noSpeechMs: 9000, maxMs: 120000 };

export class EndOfSpeech {
  constructor(opts = {}) {
    this.o = { ...DEFAULT_VAD, ...opts };
    this.elapsed = 0;
    this.speechMs = 0;
    this.silentRun = 0;
    this.done = false;
  }

  // Feed one chunk's loudness and its length in ms. Returns "end" (you finished), "nospeech" (nothing
  // was said), "toolong" (hit the cap) or null (keep listening).
  push(lvl, ms) {
    if (this.done) return null;
    this.elapsed += ms;
    if (lvl >= this.o.threshold) {
      this.speechMs += ms;
      this.silentRun = 0;
    } else {
      this.silentRun += ms;
    }
    let verdict = null;
    if (this.speechMs >= this.o.minSpeechMs && this.silentRun >= this.o.silenceMs) verdict = "end";
    else if (this.speechMs < this.o.minSpeechMs && this.elapsed >= this.o.noSpeechMs) verdict = "nospeech";
    else if (this.elapsed >= this.o.maxMs) verdict = "toolong";
    if (verdict) this.done = true;
    return verdict;
  }
}
