// Browser audio (Float32 at the device rate) -> 16 kHz mono 16-bit PCM, the format the server expects.
export function downsample(input, inRate, outRate) {
  if (outRate > inRate) throw new Error("cannot upsample");
  if (outRate === inRate) return input;
  const ratio = inRate / outRate;
  const outLen = Math.floor(input.length / ratio);
  const out = new Float32Array(outLen);
  for (let i = 0; i < outLen; i++) {
    const start = Math.floor(i * ratio);
    const end = Math.min(input.length, Math.floor((i + 1) * ratio));
    let sum = 0;
    for (let j = start; j < end; j++) sum += input[j];
    out[i] = end > start ? sum / (end - start) : 0;
  }
  return out;
}

export function floatToInt16(input) {
  const out = new Int16Array(input.length);
  for (let i = 0; i < input.length; i++) {
    const s = Math.max(-1, Math.min(1, input[i]));
    out[i] = s < 0 ? Math.round(s * 0x8000) : Math.round(s * 0x7fff);
  }
  return out;
}

// Collects samples and emits fixed-size chunks (default 100 ms at 16 kHz).
export class Chunker {
  constructor(size = 1600) {
    this.size = size;
    this.buf = [];
  }

  push(samples) {
    for (const s of samples) this.buf.push(s);
    const chunks = [];
    while (this.buf.length >= this.size) chunks.push(Int16Array.from(this.buf.splice(0, this.size)));
    return chunks;
  }
}
