import { h, clear } from "../h.js";

export function historyScreen(root, app) {
  const body = h("div", { class: "stack" });

  async function list() {
    clear(body);
    body.append(h("p", { class: "muted" }, "Loading…"));
    try {
      const rows = await app.api.sessions();
      clear(body);
      if (!rows.length) body.append(h("p", { class: "muted" }, "No sessions yet. Sessions recorded on your Mac appear here."));
      for (const r of rows) {
        body.append(h("button", { class: "qcard", "data-testid": "session", onclick: () => detail(r.id) },
          h("span", { class: "qtext" }, `#${r.id} · ${r.role || "Session"}${r.company ? " @ " + r.company : ""} · ${Math.round(r.seconds_used / 60)} min`)));
      }
    } catch (e) {
      clear(body);
      body.append(h("div", { class: "status err" }, e.message));
    }
  }

  async function detail(id) {
    clear(body);
    try {
      const d = await app.api.session(id);
      const status = h("div", { class: "status", role: "status" });
      body.append(
        h("div", { class: "row wrap" },
          h("button", { onclick: list }, "← Back"),
          h("button", { onclick: async () => {
            status.textContent = "Summarising…";
            try { await app.api.summarise(id); detail(id); } catch (e) { status.textContent = e.message; }
          } }, "Summarise"),
          h("button", { class: "danger", onclick: async () => {
            if (!confirm("Delete this session and its transcript?")) return;
            try { await app.api.deleteSession(id); list(); } catch (e) { status.textContent = e.message; }
          } }, "Delete")),
        status,
        d.summary ? h("div", { class: "card", "data-testid": "summary" }, d.summary) : null,
        h("h3", {}, "Transcript"),
        ...d.turns.map((t) => h("p", { class: t.speaker === "user" ? "you" : "" }, h("b", {}, `${t.speaker === "user" ? "You" : "Interviewer"}: `), t.text)),
        h("h3", {}, "Answers"),
        ...d.answers.map((a) => h("div", { class: "card stack" }, h("b", {}, `Q: ${a.question}`), h("div", { class: "answer" }, a.text))),
      );
    } catch (e) {
      body.append(h("div", { class: "status err" }, e.message));
    }
  }

  root.append(h("h1", {}, "History"), body);
  list();
  return () => {};
}
