import { describe, expect, it } from "vitest";
import { initialState, reduce } from "./state";

describe("reduce", () => {
  it("replaces interim transcript lines from the same speaker", () => {
    let s = reduce(initialState, { type: "transcript", speaker: "interviewer", text: "tell me", is_final: false, speech_final: false });
    s = reduce(s, { type: "transcript", speaker: "interviewer", text: "tell me about", is_final: false, speech_final: false });
    expect(s.lines).toHaveLength(1);
    expect(s.lines[0].text).toBe("tell me about");
    s = reduce(s, { type: "transcript", speaker: "interviewer", text: "tell me about X.", is_final: true, speech_final: true });
    s = reduce(s, { type: "transcript", speaker: "user", text: "sure", is_final: true, speech_final: false });
    expect(s.lines.map((l) => l.final)).toEqual([true, true]);
  });

  it("accumulates answer tokens and marks completion", () => {
    let s = reduce(initialState, { type: "answer_token", question_id: 1, text: "Hello " });
    s = reduce(s, { type: "answer_token", question_id: 1, text: "world" });
    expect(s.answers[1]).toBe("Hello world");
    expect(s.answerDone).toBe(false);
    s = reduce(s, { type: "answer_done", question_id: 1 });
    expect(s.answerDone).toBe(true);
  });

  it("ignores done for a stale question id", () => {
    let s = reduce(initialState, { type: "answer_token", question_id: 2, text: "x" });
    s = reduce(s, { type: "answer_done", question_id: 1 });
    expect(s.answerDone).toBe(false);
  });

  it("clear resets everything but keeps latency readings", () => {
    let s = reduce(initialState, { type: "latency", stage: "q", ms: 900 });
    s = reduce(s, { type: "question", text: "Why?", question_type: "technical" });
    s = reduce(s, { type: "clear" });
    expect(s.question).toBeNull();
    expect(s.latency.q).toBe(900);
  });

  it("stores answer warnings per question id", () => {
    const s = reduce(initialState, { type: "answer_warning", question_id: 2, claims: ["40%"], note: "Check" });
    expect(s.warnings[2]).toEqual({ claims: ["40%"], note: "Check" });
  });
});
