import { useCallback, useEffect, useReducer, useRef, useState } from "react";
import type { AnswerStyle, ContextFrame } from "../shared/protocol";
import { startCapture, type CaptureHandle } from "./audio/capture";
import { initialState, reduce } from "./state";
import { StreamClient } from "./ws/client";

type Settings = {
  backendUrl: string;
  resume: string;
  job_description: string;
  role: string;
  company: string;
  style: AnswerStyle;
  language: string;
};

const DEFAULTS: Settings = {
  backendUrl: "ws://localhost:8787",
  resume: "",
  job_description: "",
  role: "",
  company: "",
  style: "concise",
  language: "Python",
};

function load<T>(key: string, fallback: T): T {
  try {
    const raw = localStorage.getItem(key);
    return raw ? { ...fallback, ...JSON.parse(raw) } : fallback;
  } catch {
    return fallback;
  }
}
function save(key: string, value: unknown): void {
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch {
    /* storage unavailable: settings just won't persist */
  }
}

export function App() {
  const [state, dispatch] = useReducer(reduce, initialState);
  const [settings, setSettings] = useState<Settings>(() => load("settings", DEFAULTS));
  const [consented, setConsented] = useState<boolean>(() => load("consent", { ok: false }).ok);
  const [running, setRunning] = useState(false);
  const [status, setStatus] = useState("");
  const [showSettings, setShowSettings] = useState(false);
  const [chat, setChat] = useState("");
  const [opacity, setOpacity] = useState(1);

  const clients = useRef<{ interviewer?: StreamClient; user?: StreamClient }>({});
  const captures = useRef<CaptureHandle[]>([]);
  const answerRef = useRef<HTMLDivElement>(null);
  const chatRef = useRef<HTMLInputElement>(null);
  const linesRef = useRef(state.lines);
  linesRef.current = state.lines;

  useEffect(() => save("settings", settings), [settings]);

  const stop = useCallback(() => {
    captures.current.forEach((c) => c.stop());
    captures.current = [];
    clients.current.interviewer?.close();
    clients.current.user?.close();
    clients.current = {};
    setRunning(false);
  }, []);

  const start = useCallback(async () => {
    setStatus("Connecting…");
    const context: ContextFrame = {
      type: "context",
      resume: settings.resume,
      job_description: settings.job_description,
      role: settings.role,
      company: settings.company,
      style: settings.style,
      language: settings.language,
    };
    try {
      for (const speaker of ["interviewer", "user"] as const) {
        const client = new StreamClient(settings.backendUrl, speaker, dispatch, () => setRunning(false));
        await client.connect(context);
        clients.current[speaker] = client;
      }
    } catch {
      setStatus("Cannot reach the backend. Is it running on " + settings.backendUrl + "?");
      stop();
      return;
    }
    setRunning(true);
    const problems: string[] = [];
    for (const speaker of ["interviewer", "user"] as const) {
      try {
        const handle = await startCapture(speaker, (chunk) => clients.current[speaker]?.sendAudio(chunk));
        captures.current.push(handle);
      } catch (e) {
        problems.push(`${speaker}: ${e instanceof Error ? e.message : "capture failed"}`);
      }
    }
    setStatus(problems.join(" | "));
  }, [settings, stop]);

  const answerNow = useCallback((text: string) => {
    const t = text.trim();
    // Always send on the interviewer connection so question ids never collide.
    if (t) clients.current.interviewer?.sendJson({ type: "answer_now", text: t });
  }, []);

  useEffect(() => {
    return window.api?.onHotkey((action) => {
      if (action === "answer") {
        const last = [...linesRef.current].reverse().find((l) => l.speaker === "interviewer" && l.final);
        if (last) answerNow(last.text);
      } else if (action === "chat") chatRef.current?.focus();
      else if (action === "clear") dispatch({ type: "clear" });
      else if (action === "scroll_up") answerRef.current?.scrollBy({ top: -120, behavior: "smooth" });
      else if (action === "scroll_down") answerRef.current?.scrollBy({ top: 120, behavior: "smooth" });
      else if (action === "screenshot") setStatus("Screenshot answers arrive in Phase 4.");
    });
  }, [answerNow]);

  useEffect(() => stop, [stop]);

  useEffect(() => {
    answerRef.current?.scrollTo({ top: answerRef.current.scrollHeight });
  }, [state.answers]);

  const answer = state.currentAnswer !== null ? state.answers[state.currentAnswer] ?? "" : "";
  const set = <K extends keyof Settings>(k: K, v: Settings[K]) => setSettings((s) => ({ ...s, [k]: v }));

  if (!consented) {
    return (
      <div className="panel consent">
        <h2>Before you start</h2>
        <ul>
          <li>Tell everyone on the call that it is being transcribed. Some regions require consent.</li>
          <li>Many employers prohibit AI assistance in interviews. You are responsible for following those rules.</li>
          <li>Audio is streamed to your backend for transcription and is not stored.</li>
        </ul>
        <button
          onClick={() => {
            save("consent", { ok: true });
            setConsented(true);
          }}
        >
          I understand
        </button>
      </div>
    );
  }

  return (
    <div className="panel">
      <header>
        <strong>PrepPilot</strong>
        <div className="row">
          <button onClick={() => setShowSettings((v) => !v)}>Settings</button>
          <button className={running ? "stop" : "go"} onClick={running ? stop : start}>
            {running ? "Stop" : "Start"}
          </button>
          <button onClick={() => window.api?.quit()}>✕</button>
        </div>
      </header>

      {showSettings && (
        <section className="settings">
          <label>Backend URL<input value={settings.backendUrl} onChange={(e) => set("backendUrl", e.target.value)} /></label>
          <div className="row">
            <label>Role<input value={settings.role} onChange={(e) => set("role", e.target.value)} /></label>
            <label>Company<input value={settings.company} onChange={(e) => set("company", e.target.value)} /></label>
          </div>
          <div className="row">
            <label>Style
              <select value={settings.style} onChange={(e) => set("style", e.target.value as AnswerStyle)}>
                <option value="concise">Concise bullets</option>
                <option value="star">STAR</option>
                <option value="natural">Natural</option>
                <option value="detailed">Detailed</option>
              </select>
            </label>
            <label>Code language<input value={settings.language} onChange={(e) => set("language", e.target.value)} /></label>
          </div>
          <label>Resume (paste text)<textarea rows={4} value={settings.resume} onChange={(e) => set("resume", e.target.value)} /></label>
          <label>Job description<textarea rows={4} value={settings.job_description} onChange={(e) => set("job_description", e.target.value)} /></label>
          <label>Opacity
            <input type="range" min={0.3} max={1} step={0.05} value={opacity}
              onChange={(e) => { const v = Number(e.target.value); setOpacity(v); void window.api?.setOpacity(v); }} />
          </label>
          <small>Changes apply the next time you press Start.</small>
        </section>
      )}

      {status && <div className="status">{status}</div>}
      {state.error && <div className="status err">{state.error}</div>}

      <section className="transcript">
        {state.lines.slice(-8).map((l, i) => (
          <div key={i} className={`${l.speaker} ${l.final ? "" : "interim"}`}>
            <b>{l.speaker === "interviewer" ? "Interviewer" : "You"}:</b> {l.text}
          </div>
        ))}
      </section>

      {state.question && <div className="question"><span className="tag">{state.question.type}</span>{state.question.text}</div>}

      <section className="answer" ref={answerRef}>
        {answer || <span className="muted">Suggested answers appear here.</span>}
        {!state.answerDone && <span className="cursor">▍</span>}
      </section>

      <form className="chat" onSubmit={(e) => { e.preventDefault(); answerNow(chat); setChat(""); }}>
        <input ref={chatRef} placeholder="Ask anything…  (⌘⇧Space)" value={chat} onChange={(e) => setChat(e.target.value)} />
      </form>

      <footer>
        {Object.entries(state.latency).map(([k, v]) => (
          <span key={k}>{k.replaceAll("_", " ")}: {Math.round(v)} ms</span>
        ))}
        <span className="muted">⌘⇧↵ answer · ⌘⇧⌫ clear · ⌘⇧H hide</span>
      </footer>
    </div>
  );
}
