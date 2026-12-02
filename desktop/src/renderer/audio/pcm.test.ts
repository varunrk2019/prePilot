import { describe, expect, it } from "vitest";
import { Chunker, downsample, floatToInt16 } from "./pcm";

describe("downsample", () => {
  it("averages 48k -> 16k (factor 3)", () => {
    const out = downsample(Float32Array.from([0, 0.3, 0.6, 1, 1, 1]), 48000, 16000);
    expect(out.length).toBe(2);
    expect(out[0]).toBeCloseTo(0.3);
    expect(out[1]).toBeCloseTo(1);
  });
  it("returns input when rates match", () => {
    const x = Float32Array.from([0.1, 0.2]);
    expect(downsample(x, 16000, 16000)).toBe(x);
  });
  it("refuses to upsample", () => {
    expect(() => downsample(new Float32Array(4), 8000, 16000)).toThrow();
  });
});

describe("floatToInt16", () => {
  it("scales and clamps", () => {
    const out = floatToInt16(Float32Array.from([0, 1, -1, 2, -2, 0.5]));
    expect(Array.from(out)).toEqual([0, 32767, -32768, 32767, -32768, 16384]);
  });
});

describe("Chunker", () => {
  it("emits full chunks and keeps the remainder", () => {
    const c = new Chunker(4);
    expect(c.push(Int16Array.from([1, 2, 3]))).toHaveLength(0);
    const out = c.push(Int16Array.from([4, 5, 6, 7, 8, 9]));
    expect(out.map((a) => Array.from(a))).toEqual([[1, 2, 3, 4], [5, 6, 7, 8]]);
  });
});
