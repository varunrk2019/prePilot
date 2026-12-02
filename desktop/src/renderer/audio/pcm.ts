/** Convert browser audio (Float32, device sample rate) to 16 kHz mono 16-bit PCM for the backend. */

export function downsample(input: Float32Array, inRate: number, outRate: number): Float32Array {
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

export function floatToInt16(input: Float32Array): Int16Array {
  const out = new Int16Array(input.length);
  for (let i = 0; i < input.length; i++) {
    const s = Math.max(-1, Math.min(1, input[i]));
    out[i] = s < 0 ? Math.round(s * 0x8000) : Math.round(s * 0x7fff);
  }
  return out;
}

/** Collects samples and emits fixed-size chunks (default 100 ms at 16 kHz). */
export class Chunker {
  private buf: number[] = [];
  constructor(private readonly size = 1600) {}
  push(samples: Int16Array): Int16Array[] {
    for (const s of samples) this.buf.push(s);
    const chunks: Int16Array[] = [];
    while (this.buf.length >= this.size) chunks.push(Int16Array.from(this.buf.splice(0, this.size)));
    return chunks;
  }
}
