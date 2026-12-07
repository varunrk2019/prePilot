import { ApiError } from "../api.js";
import { h, clear } from "../h.js";
import * as store from "../store.js";

export function settingsScreen(root, app) {
  const p = store.profile();
  const status = h("div", { class: "status", role: "status", "data-testid": "settings-status" });
  const docsBox = h("div", { class: "stack" });
  const say = (msg, kind = "") => {
    clear(status);
    status.className = `status ${kind}`;
    status.append(msg);
  };

  const token = h("input", { type: "password", id: "token", autocomplete: "off", value: store.get("pp_token", "") ,
    placeholder: "Paste APP_SECRET from your Mac's .env file", "aria-label": "Token" });
  const role = h("input", { id: "role", value: p.role, placeholder: "e.g. Senior Backend Engineer", "aria-label": "Role" });
  const company = h("input", { id: "company", value: p.company, placeholder: "e.g. Acme", "aria-label": "Company" });
  const jd = h("textarea", { id: "jd", rows: 5, placeholder: "Paste the job description (optional)", "aria-label": "Job description" });
  jd.value = p.job_description;
  const style = h("select", { id: "style", "aria-label": "Answer style" },
    ...[["spoken", "Interview voice (recommended)"], ["concise", "Concise bullets"], ["star", "STAR"], ["natural", "Natural"], ["detailed", "Detailed"]]
      .map(([v, t]) => h("option", { value: v, selected: v === p.style }, t)));

  const saveAll = () => {
    store.set("pp_token", token.value.trim());
    if (token.value.trim()) document.querySelectorAll("[data-testid=need-token]").forEach((n) => n.remove());
    store.set("pp_profile", { role: role.value.trim(), company: company.value.trim(), job_description: jd.value.trim(), style: style.value });
    app.refreshApi();
  };

  async function loadDocs() {
    clear(docsBox);
    if (!app.api) return;
    try {
      const docs = await app.api.docs();
      if (!docs.length) docsBox.append(h("p", { class: "muted" }, "No documents yet."));
      for (const d of docs) {
        docsBox.append(h("div", { class: "row between doc" },
          h("span", {}, `${d.kind === "facts" ? "My details" : d.kind}: ${d.filename} (${d.chars} chars)`),
          h("button", { class: "small danger", "aria-label": `Delete ${d.filename}`, onclick: async () => {
            if (!confirm(`Delete ${d.filename}?`)) return;
            try { await app.api.deleteDoc(d.id); loadDocs(); } catch (e) { say(e.message, "err"); }
          } }, "Delete")));
      }
    } catch (e) {
      docsBox.append(h("p", { class: "muted" }, e instanceof ApiError ? e.message : "Could not load documents."));
    }
  }

  const file = h("input", { type: "file", id: "resume-file", accept: ".pdf,.docx,.txt,.md", "aria-label": "Upload résumé" });
  file.addEventListener("change", async () => {
    const f = file.files && file.files[0];
    if (!f) return;
    saveAll();
    say("Uploading…");
    try {
      const d = await app.api.uploadResume(f);
      say(`Résumé saved: ${d.filename} (${d.chars} characters)`, "ok");
      loadDocs();
    } catch (e) {
      say(e.message, "err");
    }
  });

  root.append(
    h("h1", {}, "Settings"),
    h("section", { class: "card stack" },
      h("h2", {}, "Connect to your Mac"),
      h("p", { class: "muted" }, "This page is served by the PrepPilot server on your Mac. Paste the token from its .env file (APP_SECRET)."),
      h("label", { for: "token" }, "Token"), token,
      h("button", { class: "primary", id: "save-conn", onclick: async () => {
        saveAll();
        say("Checking…");
        try {
          const b = await app.api.billing();
          say(`Connected. ${b.free_sessions_left} free sessions left.`, "ok");
          loadDocs();
        } catch (e) { say(e.message, "err"); }
      } }, "Save and test connection"),
    ),
    h("section", { class: "card stack" },
      h("h2", {}, "About the job"),
      h("label", { for: "role" }, "Role"), role,
      h("label", { for: "company" }, "Company"), company,
      h("label", { for: "jd" }, "Job description"), jd,
      h("label", { for: "style" }, "Answer style"), style,
      h("button", { id: "save-profile", onclick: () => { saveAll(); say("Saved.", "ok"); } }, "Save"),
    ),
    h("section", { class: "card stack" },
      h("h2", {}, "Your résumé"),
      h("p", { class: "muted" }, "PDF, Word, text or Markdown, up to 5 MB. Answers use only what is in it, plus details you add in the Résumé tab."),
      file, docsBox,
    ),
    status,
    h("section", { class: "card stack" },
      h("h2", {}, "Good to know"),
      h("p", { class: "muted" }, "Your voice is sent to your own server for transcription and is not stored. Practice tool: use AI help only where it is allowed."),
      h("p", { class: "muted" }, "Tip: in Chrome choose Menu, then Add to Home screen, to install it like an app."),
    ),
  );
  loadDocs();
  return () => {};
}
