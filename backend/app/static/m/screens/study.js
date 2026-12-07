import { h, clear } from "../h.js";
import { canSpeak, speak, stopSpeaking } from "../speech.js";
import * as store from "../store.js";

const cache = new Map();

export function answerKey(question, p) {
  return [question, p.role, p.company, p.style].join("|");
}

export async function fetchAnswer(app, item, { fresh = false } = {}) {
  const p = store.profile();
  const key = answerKey(item.question, p);
  if (!fresh && cache.has(key)) return cache.get(key);
  const saved = store.get("pp_answers", {});
  if (!fresh && saved[key]) {
    cache.set(key, saved[key]);
    return saved[key];
  }
  const r = await app.api.answer({
    question: item.question, qtype: item.qtype, style: p.style, role: p.role, company: p.company,
    job_description: p.job_description,
  });
  cache.set(key, r);
  const keys = Object.keys(saved);
  if (keys.length > 60) delete saved[keys[0]]; // keep the offline cache small
  saved[key] = r;
  store.set("pp_answers", saved);
  return r;
}

export function renderAnswer(box, r) {
  clear(box);
  if (r.warning) {
    box.append(h("div", { class: "warn", role: "alert", "data-testid": "answer-warning" },
      `⚠ ${r.warning.note}${r.warning.claims.length ? " " + r.warning.claims.join(", ") : ""}`));
  }
  box.append(h("div", { class: "answer", "data-testid": "answer-text" }, r.answer));
}

export function studyScreen(root, app) {
  let topics = [];
  let topic = store.get("pp_topic", "ai");
  const known = new Set(store.get("pp_known", []));
  const list = h("div", { class: "stack" });
  const chips = h("div", { class: "chips", role: "tablist" });

  async function loadTopics() {
    try {
      topics = await app.api.topics();
      renderChips();
      loadQuestions();
    } catch (e) {
      clear(list);
      list.append(h("div", { class: "status err" }, e.message));
    }
  }

  function renderChips() {
    clear(chips);
    for (const t of topics) {
      chips.append(h("button", { class: `chip${t.id === topic ? " active" : ""}`, role: "tab", "aria-selected": String(t.id === topic),
        onclick: () => { topic = t.id; store.set("pp_topic", topic); renderChips(); loadQuestions(); } }, t.title));
    }
  }

  async function loadQuestions() {
    clear(list);
    list.append(h("p", { class: "muted" }, "Loading…"));
    try {
      const data = await app.api.questions(topic);
      clear(list);
      const doneCount = data.questions.filter((q) => known.has(q.question)).length;
      list.append(h("p", { class: "muted", "data-testid": "progress" }, `${doneCount} of ${data.questions.length} marked as known`));
      data.questions.forEach((q, i) => {
        list.append(h("button", { class: `qcard${known.has(q.question) ? " known" : ""}`, "data-testid": "question",
          onclick: () => openSheet(data.questions, i) },
          h("span", { class: "qtext" }, q.question), known.has(q.question) ? h("span", { class: "tick" }, "✓") : null));
      });
    } catch (e) {
      clear(list);
      list.append(h("div", { class: "status err" }, e.message));
    }
  }

  function openSheet(questions, index) {
    const item = questions[index];
    const body = h("div", { class: "stack" });
    const sheet = h("div", { class: "sheet", role: "dialog", "aria-modal": "true", "aria-label": "Answer" });
    let speaking = false;
    let current = null;

    const close = () => { stopSpeaking(); sheet.remove(); document.body.classList.remove("noscroll"); loadQuestions(); };
    const knownBtn = h("button", { onclick: () => {
      if (known.has(item.question)) known.delete(item.question); else known.add(item.question);
      store.set("pp_known", [...known]);
      knownBtn.textContent = known.has(item.question) ? "✓ Known (tap to undo)" : "Mark as known";
    } }, known.has(item.question) ? "✓ Known (tap to undo)" : "Mark as known");
    const speakBtn = h("button", { onclick: () => {
      if (speaking) { stopSpeaking(); speaking = false; speakBtn.textContent = "🔊 Read aloud"; return; }
      if (current && speak(current.answer, () => { speaking = false; speakBtn.textContent = "🔊 Read aloud"; })) {
        speaking = true; speakBtn.textContent = "⏹ Stop";
      }
    } }, "🔊 Read aloud");
    if (!canSpeak()) speakBtn.disabled = true;

    async function load(fresh) {
      clear(body);
      body.append(h("p", { class: "muted", "data-testid": "loading" }, "Writing an answer in your voice…"));
      try {
        current = await fetchAnswer(app, item, { fresh });
        clear(body);
        renderAnswer(body, current);
      } catch (e) {
        clear(body);
        body.append(h("div", { class: "status err", role: "alert" }, e.message));
      }
    }

    sheet.append(
      h("div", { class: "sheet-bar" }, h("button", { class: "small", "aria-label": "Close", onclick: close }, "← Back"),
        h("span", { class: "muted" }, `${index + 1} / ${questions.length}`)),
      h("h2", { class: "sheet-q", "data-testid": "sheet-question" }, item.question),
      body,
      h("div", { class: "row wrap" }, speakBtn, knownBtn, h("button", { onclick: () => load(true) }, "↻ New answer")),
      h("div", { class: "row between" },
        h("button", { disabled: index === 0, onclick: () => { sheet.remove(); openSheet(questions, index - 1); } }, "‹ Previous"),
        h("button", { class: "primary", disabled: index === questions.length - 1, onclick: () => { sheet.remove(); openSheet(questions, index + 1); } }, "Next ›")),
    );
    document.body.append(sheet);
    document.body.classList.add("noscroll");
    load(false);
  }

  root.append(h("h1", {}, "Study"),
    h("p", { class: "muted" }, "Tap a question to see an answer written in your own voice, from your résumé."),
    chips, list);
  loadTopics();
  return () => { stopSpeaking(); document.querySelectorAll(".sheet").forEach((s) => s.remove()); document.body.classList.remove("noscroll"); };
}
