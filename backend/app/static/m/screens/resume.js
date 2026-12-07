import { h, clear } from "../h.js";

export function resumeScreen(root, app) {
  const out = h("div", { class: "stack" });
  const status = h("div", { class: "status", role: "status" });
  const analyse = h("button", { class: "primary", id: "analyse" }, "Analyse my résumé");

  analyse.addEventListener("click", async () => {
    analyse.disabled = true;
    clear(status);
    status.className = "status";
    status.append("Reading your résumé… this can take a few seconds.");
    try {
      const { points } = await app.api.deepDive(10);
      clear(status);
      clear(out);
      points.forEach((p, i) => out.append(card(p, i)));
    } catch (e) {
      clear(status);
      status.className = "status err";
      status.append(e.message);
    } finally {
      analyse.disabled = false;
    }
  });

  function card(p, i) {
    const note = h("textarea", { rows: 4, "data-testid": "details", "aria-label": `Your details for point ${i + 1}`,
      placeholder: "Your role, numbers, what went wrong, what you chose and why…" });
    const saved = h("small", { class: "ok", "data-testid": "saved" });
    const save = h("button", { disabled: true, onclick: async () => {
      try {
        await app.api.saveNotes(p.point.slice(0, 80), `Résumé point: ${p.point}\nMy details: ${note.value.trim()}`);
        saved.textContent = "Saved: used in answers";
      } catch (e) { saved.textContent = e.message; }
    } }, "Save my details");
    note.addEventListener("input", () => { save.disabled = !note.value.trim(); saved.textContent = ""; });
    return h("section", { class: "card stack", "data-testid": "dive-point" },
      h("h3", {}, p.point),
      p.why_asked ? h("p", { class: "muted" }, p.why_asked) : null,
      h("h4", {}, "Likely follow-ups"), h("ul", {}, p.followups.map((f) => h("li", {}, f))),
      p.concepts.length ? h("p", { class: "muted" }, `Be ready on: ${p.concepts.join(", ")}`) : null,
      p.missing.length ? [h("h4", {}, "Tell the tool, so answers use your real details"),
        h("ul", {}, p.missing.map((m) => h("li", {}, m))), note, h("div", { class: "row" }, save, saved)] : null);
  }

  root.append(h("h1", {}, "Résumé prep"),
    h("p", { class: "muted" }, "It predicts the follow-up questions for each point and asks for details only you know. Your answers are saved and used when it writes answers for you."),
    analyse, status, out);
  return () => {};
}
