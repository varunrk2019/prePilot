import { useCallback, useEffect, useState } from "react";
import type { Api, Brief, Detail } from "../api";

export function HistoryTab({ api }: { api: Api }) {
  const [rows, setRows] = useState<Brief[]>([]);
  const [open, setOpen] = useState<Detail | null>(null);
  const [err, setErr] = useState("");

  const refresh = useCallback(async () => {
    try {
      setRows(await api.listSessions());
      setErr("");
    } catch (e) {
      setErr(e instanceof Error ? e.message : "request failed");
    }
  }, [api]);

  useEffect(() => { void refresh(); }, [refresh]);

  async function view(id: number) {
    try { setOpen(await api.getSession(id)); } catch (e) { setErr(e instanceof Error ? e.message : "failed"); }
  }
  async function summarise(id: number) {
    try { await api.summarise(id); await view(id); } catch (e) { setErr(e instanceof Error ? e.message : "failed"); }
  }
  async function remove(id: number) {
    if (!window.confirm("Delete this session and its transcript?")) return;
    try { await api.deleteSession(id); setOpen(null); await refresh(); } catch (e) { setErr(e instanceof Error ? e.message : "failed"); }
  }

  if (open) {
    return (
      <section className="tab history">
        <div className="row">
          <button onClick={() => setOpen(null)}>← Back</button>
          <button onClick={() => summarise(open.id)}>Summarise</button>
          <button className="stop" onClick={() => remove(open.id)}>Delete</button>
        </div>
        {err && <div className="status err">{err}</div>}
        {open.summary && <div className="question" style={{ whiteSpace: "pre-wrap" }}>{open.summary}</div>}
        <div className="transcript">
          {open.turns.map((t, i) => <div key={i} className={t.speaker}><b>{t.speaker}:</b> {t.text}</div>)}
        </div>
        {open.answers.map((a, i) => (
          <div key={i} className="answer-item"><b>Q:</b> {a.question}<div className="answer">{a.text}</div></div>
        ))}
      </section>
    );
  }
  return (
    <section className="tab history">
      <button onClick={refresh}>Refresh</button>
      {err && <div className="status err">{err}</div>}
      {rows.length === 0 && <span className="muted">No sessions yet.</span>}
      {rows.map((r) => (
        <button key={r.id} className="session-row" onClick={() => view(r.id)}>
          #{r.id} · {r.role || "Session"} {r.company && `@ ${r.company}`} · {Math.round(r.seconds_used / 60)} min
        </button>
      ))}
    </section>
  );
}
