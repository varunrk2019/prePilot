import { useState } from "react";
import type { Api, DivePoint } from "../api";

/** Interview prep for the résumé: likely follow-ups per point, and the details the tool is missing. */
export function ResumeTab({ api }: { api: Api }) {
  const [points, setPoints] = useState<DivePoint[]>([]);
  const [notes, setNotes] = useState<Record<number, string>>({});
  const [saved, setSaved] = useState<Record<number, boolean>>({});
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  async function analyse() {
    setBusy(true);
    setErr("");
    try {
      setPoints((await api.deepDive(10)).points);
      setNotes({});
      setSaved({});
    } catch (e) {
      setErr(e instanceof Error ? e.message : "request failed");
    } finally {
      setBusy(false);
    }
  }

  async function save(i: number) {
    const p = points[i];
    const text = `Résumé point: ${p.point}\nMy details: ${notes[i].trim()}`;
    try {
      await api.saveNotes(p.point.slice(0, 80), text);
      setSaved((s) => ({ ...s, [i]: true }));
    } catch (e) {
      setErr(e instanceof Error ? e.message : "save failed");
    }
  }

  return (
    <section className="tab resume">
      <div className="row">
        <button disabled={busy} onClick={analyse}>{points.length ? "Re-analyse résumé" : "Analyse my résumé"}</button>
        <small>Upload your résumé in Settings first.</small>
      </div>
      {err && <div className="status err">{err}</div>}
      {points.map((p, i) => (
        <div key={i} className="dive" data-testid="dive-point">
          <b>{p.point}</b>
          {p.why_asked && <div className="muted">{p.why_asked}</div>}
          <div className="dive-h">Likely follow-ups</div>
          <ul>{p.followups.map((f, j) => <li key={j}>{f}</li>)}</ul>
          {p.concepts.length > 0 && <div className="muted">Be ready on: {p.concepts.join(", ")}</div>}
          {p.missing.length > 0 && (
            <>
              <div className="dive-h">Tell the tool, so answers use your real details</div>
              <ul>{p.missing.map((m, j) => <li key={j}>{m}</li>)}</ul>
              <textarea rows={3} placeholder="Your role, numbers, what went wrong, what you chose and why…"
                value={notes[i] ?? ""} onChange={(e) => { setNotes((n) => ({ ...n, [i]: e.target.value })); setSaved((s) => ({ ...s, [i]: false })); }} />
              <div className="row">
                <button disabled={!(notes[i] ?? "").trim()} onClick={() => save(i)}>Save my details</button>
                {saved[i] && <small data-testid="dive-saved">Saved: used in live answers</small>}
              </div>
            </>
          )}
        </div>
      ))}
    </section>
  );
}
