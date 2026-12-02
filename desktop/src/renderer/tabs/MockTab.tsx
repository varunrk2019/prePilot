import { useState } from "react";
import type { Api, MockScore } from "../api";

type Props = { api: Api; role: string; company: string; jobDescription: string };

export function MockTab({ api, role, company, jobDescription }: Props) {
  const [kind, setKind] = useState("mixed");
  const [difficulty, setDifficulty] = useState("medium");
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [score, setScore] = useState<MockScore | null>(null);
  const [history, setHistory] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  async function next() {
    setBusy(true);
    setErr("");
    setScore(null);
    setAnswer("");
    try {
      const { question: q } = await api.mockQuestion({ role, company, job_description: jobDescription, kind, difficulty, previous: history });
      setQuestion(q);
      setHistory((h) => [...h, q]);
      try {
        window.speechSynthesis.cancel();
        window.speechSynthesis.speak(new SpeechSynthesisUtterance(q));
      } catch {
        /* speech not available: the question is still shown on screen */
      }
    } catch (e) {
      setErr(e instanceof Error ? e.message : "request failed");
    } finally {
      setBusy(false);
    }
  }

  async function submit() {
    setBusy(true);
    setErr("");
    try {
      setScore(await api.mockScore({ question, answer, role }));
    } catch (e) {
      setErr(e instanceof Error ? e.message : "request failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="tab mock">
      <div className="row">
        <select aria-label="Question type" value={kind} onChange={(e) => setKind(e.target.value)}>
          {["mixed", "behavioral", "technical", "coding", "system_design"].map((k) => <option key={k}>{k}</option>)}
        </select>
        <select aria-label="Difficulty" value={difficulty} onChange={(e) => setDifficulty(e.target.value)}>
          {["easy", "medium", "hard"].map((k) => <option key={k}>{k}</option>)}
        </select>
        <button disabled={busy} onClick={next}>{question ? "Next question" : "Start mock interview"}</button>
      </div>
      {err && <div className="status err">{err}</div>}
      {question && <div className="question" data-testid="mock-question">{question}</div>}
      {question && (
        <>
          <textarea rows={5} placeholder="Type your answer…" value={answer} onChange={(e) => setAnswer(e.target.value)} />
          <button disabled={busy || !answer.trim()} onClick={submit}>Score my answer</button>
        </>
      )}
      {score && (
        <div className="score" data-testid="mock-score">
          <div className="row">
            <span>Structure {score.structure}/5</span>
            <span>Relevance {score.relevance}/5</span>
            <span>Clarity {score.clarity}/5</span>
          </div>
          <ul>{score.tips.map((t, i) => <li key={i}>{t}</li>)}</ul>
        </div>
      )}
    </section>
  );
}
