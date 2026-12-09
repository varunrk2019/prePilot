// Unit tests for the phone app's pure logic. Run: node --test e2e/
import assert from "node:assert/strict";
import test from "node:test";

import { Api, ApiError } from "../backend/app/static/m/api.js";
import { countFillers, countWords, formatClock, speakingTips, wordsPerMinute } from "../backend/app/static/m/metrics.js";
import { EndOfSpeech, level } from "../backend/app/static/m/vad.js";
import { Chunker, downsample, floatToInt16 } from "../backend/app/static/m/pcm.js";
import * as store from "../backend/app/static/m/store.js";
import { answerKey } from "../backend/app/static/m/screens/study.js";

test("downsample averages 48k to 16k and refuses to upsample", () => {
  const out = downsample(Float32Array.from([0, 0.3, 0.6, 1, 1, 1]), 48000, 16000);
  assert.equal(out.length, 2);
  assert.ok(Math.abs(out[0] - 0.3) < 1e-6 && Math.abs(out[1] - 1) < 1e-6);
  const same = Float32Array.from([0.1]);
  assert.equal(downsample(same, 16000, 16000), same);
  assert.throws(() => downsample(new Float32Array(4), 8000, 16000));
});

test("floatToInt16 scales and clamps", () => {
  assert.deepEqual(Array.from(floatToInt16(Float32Array.from([0, 1, -1, 2, -2, 0.5]))), [0, 32767, -32768, 32767, -32768, 16384]);
});

test("Chunker emits full chunks and keeps the remainder", () => {
  const c = new Chunker(4);
  assert.equal(c.push(Int16Array.from([1, 2, 3])).length, 0);
  const out = c.push(Int16Array.from([4, 5, 6, 7, 8, 9]));
  assert.deepEqual(out.map((a) => Array.from(a)), [[1, 2, 3, 4], [5, 6, 7, 8]]);
});

test("word and filler counting", () => {
  assert.equal(countWords("I led a Kafka migration, didn't I?"), 7);
  const f = countFillers("So, um, I basically led it, you know, and um it worked.");
  assert.equal(f.byWord.um, 2);
  assert.equal(f.byWord.basically, 1);
  assert.equal(f.byWord["you know"], 1);
  assert.equal(f.total, 4);
  assert.equal(countFillers("I would like to lead this, something like that").total, 0); // real uses of 'like'
  assert.equal(countFillers("It was, like, really hard and like, not fun").byWord.like, 2);   // filler uses
});

test("speaking pace needs enough time to be meaningful", () => {
  assert.equal(wordsPerMinute(100, 2), null);
  assert.equal(wordsPerMinute(150, 60), 150);
  assert.equal(formatClock(0), "0:00");
  assert.equal(formatClock(75.9), "1:15");
  assert.equal(formatClock(-3), "0:00");
});

test("speaking tips react to length, pace, fillers and first person", () => {
  const long = "word ".repeat(250);
  assert.ok(speakingTips({ words: 250, seconds: 120 }, long).some((t) => t.includes("ran long")));
  assert.ok(speakingTips({ words: 20, seconds: 10 }, "I did a thing").some((t) => t.includes("very short")));
  assert.ok(speakingTips({ words: 200, seconds: 60 }, "I " + "word ".repeat(199)).some((t) => t.includes("fast")));
  const filler = "I um " .repeat(6) + "word ".repeat(40);
  assert.ok(speakingTips({ words: 100, seconds: 60 }, filler).some((t) => t.includes("filler")));
  assert.ok(speakingTips({ words: 100, seconds: 60 }, "word ".repeat(100)).some((t) => t.includes("first person")));
  assert.deepEqual(speakingTips({ words: 130, seconds: 60 }, "I led it. " + "we did ".repeat(60)), []);
});

test("store works without localStorage (private mode) and merges the profile defaults", () => {
  assert.equal(store.get("missing", "dflt"), "dflt");
  store.set("k", { a: 1 });
  assert.deepEqual(store.get("k"), { a: 1 });
  assert.equal(store.profile().style, "spoken");
  store.set("pp_profile", { role: "SWE" });
  assert.deepEqual(store.profile(), { role: "SWE", company: "", job_description: "", style: "spoken" });
});

test("answer cache key depends on who you are applying as", () => {
  const a = answerKey("Q?", { role: "A", company: "X", style: "spoken" });
  assert.notEqual(a, answerKey("Q?", { role: "B", company: "X", style: "spoken" }));
  assert.notEqual(a, answerKey("Q?", { role: "A", company: "X", style: "star" }));
});

test("Api sends the bearer token and explains common failures", async () => {
  const calls = [];
  globalThis.fetch = async (url, init) => {
    calls.push([url, init]);
    const status = calls.length === 1 ? 200 : calls.length === 2 ? 401 : calls.length === 3 ? 502 : 200;
    if (calls.length === 5) throw new TypeError("network down");
    return new Response(status === 200 ? JSON.stringify({ ok: 1 }) : JSON.stringify({ detail: status === 502 ? "The AI provider's rate limit was reached" : "x" }), { status });
  };
  const api = new Api("http://phone.test/", "tok");
  assert.deepEqual(await api.topics(), { ok: 1 });
  assert.equal(calls[0][0], "http://phone.test/study/topics");
  assert.equal(new Headers(calls[0][1].headers).get("Authorization"), "Bearer tok");
  await assert.rejects(api.topics(), (e) => e instanceof ApiError && e.status === 401 && /APP_SECRET/.test(e.message));
  await assert.rejects(api.answer({ question: "q" }), (e) => e.status === 502 && /rate limit/.test(e.message));
  const ok = await api.answer({ question: "q" });
  assert.deepEqual(ok, { ok: 1 });
  assert.equal(new Headers(calls[3][1].headers).get("Content-Type"), "application/json");
  await assert.rejects(api.topics(), (e) => e.status === 0 && /Cannot reach the server/.test(e.message));
});

test("Api turns validation errors into a plain sentence and handles 204", async () => {
  globalThis.fetch = async () => new Response(JSON.stringify({ detail: [{ msg: "bad" }] }), { status: 422 });
  await assert.rejects(new Api("http://x", "t").answer({}), (e) => e.status === 422 && /check the values/.test(e.message));
  globalThis.fetch = async () => new Response(null, { status: 204 });
  assert.equal(await new Api("http://x", "t").deleteDoc(1), null);
});

test("level is the RMS loudness of a chunk", () => {
  assert.equal(level(new Int16Array(0)), 0);
  assert.equal(level(new Int16Array(100)), 0);
  assert.ok(Math.abs(level(Int16Array.from([16384, -16384, 16384, -16384])) - 0.5) < 1e-6);
});

test("EndOfSpeech waits for speech, then a pause", () => {
  const e = new EndOfSpeech({ threshold: 0.1, silenceMs: 1000, minSpeechMs: 500, noSpeechMs: 5000, maxMs: 20000 });
  for (let i = 0; i < 10; i++) assert.equal(e.push(0.5, 100), null); // 1s of talking
  for (let i = 0; i < 9; i++) assert.equal(e.push(0, 100), null); // 0.9s pause: keep listening
  assert.equal(e.push(0, 100), "end");
  assert.equal(e.push(0, 100), null); // reports once
});

test("a short pause mid-answer does not end it", () => {
  const e = new EndOfSpeech({ threshold: 0.1, silenceMs: 1000, minSpeechMs: 500 });
  for (let i = 0; i < 6; i++) e.push(0.5, 100);
  for (let i = 0; i < 8; i++) assert.equal(e.push(0, 100), null);
  for (let i = 0; i < 6; i++) assert.equal(e.push(0.5, 100), null); // talks again, silence resets
  for (let i = 0; i < 9; i++) assert.equal(e.push(0, 100), null);
  assert.equal(e.push(0, 100), "end");
});

test("EndOfSpeech gives up on silence and on very long answers", () => {
  const quiet = new EndOfSpeech({ noSpeechMs: 1000 });
  let v = null;
  for (let i = 0; i < 10 && !v; i++) v = quiet.push(0, 100);
  assert.equal(v, "nospeech");
  const long = new EndOfSpeech({ threshold: 0.1, silenceMs: 99999, maxMs: 1000 });
  v = null;
  for (let i = 0; i < 10 && !v; i++) v = long.push(0.5, 100);
  assert.equal(v, "toolong");
});
