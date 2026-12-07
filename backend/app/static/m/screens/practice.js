import { h, clear } from "../h.js";
import { countFillers, countWords, formatClock, speakingTips, wordsPerMinute } from "../metrics.js";
import { MicError, Transcriber, micUnsupported, startMic } from "../mic.js";
import { canSpeak, speak, stopSpeaking } from "../speech.js";
import * as store from "../store.js";
import { fetchAnswer, renderAnswer } from "./study.js";

function shuffle(a) {
  const b = a.slice();
  for (let i = b.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [b[i], b[j]] = [b[j], b[i]];
  }
  return b;
}

export function practiceScreen(root, app) {
  const view = h("div", { class: "stack" });
  let topics = [];
  let topicId = store.get("pp_ptopic", "mixed");
  let queue = [];
  let idx = -1;
  let mic = null;
  let tr = null;
  let timer = null;
  let startedAt = 0;
  let liveEl = null;
  let clockEl = null;
  const st = { phase: "idle", question: null, transcript: "", secs: 0, result: null, problem: "", error: "", model: null };

  const token = () => store.get("pp_token", "");

  async function loadQueue() {
    const ids = topicId === "mixed" ? topics.map((t) => t.id) : [topicId];
    const lists = await Promise.all(ids.map((id) => app.api.questions(id)));
    queue = shuffle(lists.flatMap((l) => l.questions));
    idx = -1;
  }

  async function nextQuestion() {
    stopAll();
    try {
      if (!queue.length) await loadQueue();
    } catch (e) {
      st.error = e.message;
      st.phase = "idle";
      render();
      return;
    }
    idx = (idx + 1) % queue.length;
    Object.assign(st, { question: queue[idx], transcript: "", secs: 0, result: null, problem: "", error: "", model: null, phase: "asking" });
    speak(st.question.question);
    render();
  }

  function stopAll() {
    stopSpeaking();
    if (timer) { clearInterval(timer); timer = null; }
    if (mic) { mic.stop(); mic = null; }
    if (tr) { tr.close(); tr = null; }
  }

  // The speech service refused or dropped us (for example no speech-to-text key on the server):
  // say why and let the user type, whichever order the microphone and the server event arrive in.
  function fallBackToTyping() {
    const why = st.error || "The connection to the server was lost.";
    stopAll();
    st.error = "";
    st.problem = `${why} You can type your answer instead.`;
    st.phase = "typed";
    render();
  }

  async function startRecording() {
    stopSpeaking();
    st.error = "";
    const unsupported = micUnsupported();
    if (unsupported) {
      st.problem = unsupported.message;
      st.phase = "typed";
      render();
      return;
    }
    st.phase = "starting";
    try {
      tr = new Transcriber(location.origin, token(), {
        onText: (t) => { st.transcript = t; if (liveEl) liveEl.textContent = t || "Listening…"; },
        onError: (m) => { st.error = m; },
        onClose: () => { if (st.phase === "starting" || st.phase === "recording") fallBackToTyping(); },
      });
      await tr.open();
      mic = await startMic((c) => tr && tr.send(c));
    } catch (e) {
      stopAll();
      st.problem = e instanceof MicError ? e.message : (e.message || "Could not start recording.");
      st.phase = "typed";
      render();
      return;
    }
    if (st.phase !== "starting" || (tr && tr.dead)) {
      if (st.phase === "starting") fallBackToTyping();
      return;
    }
    startedAt = Date.now();
    st.phase = "recording";
    render();
    timer = setInterval(() => { if (clockEl) clockEl.textContent = formatClock((Date.now() - startedAt) / 1000); }, 500);
  }

  async function stopRecording() {
    st.secs = (Date.now() - startedAt) / 1000;
    if (timer) { clearInterval(timer); timer = null; }
    if (mic) { mic.stop(); mic = null; }
    st.phase = "finishing";
    render();
    const text = tr ? await tr.finish() : st.transcript;
    tr = null;
    st.transcript = text;
    st.phase = "review";
    render();
  }

  async function score() {
    const answer = st.transcript.trim();
    if (!answer) { st.error = "Say or type an answer first."; render(); return; }
    st.phase = "scoring";
    render();
    try {
      const p = store.profile();
      const s = await app.api.mockScore({ question: st.question.question, answer, role: p.role });
      const words = countWords(answer);
      st.result = { ...s, words, secs: st.secs, wpm: wordsPerMinute(words, st.secs), fillers: countFillers(answer).total,
        tips: [...s.tips, ...(st.secs ? speakingTips({ words, seconds: st.secs }, answer) : [])] };
      st.phase = "result";
    } catch (e) {
      st.error = e.message;
      st.phase = "review";
    }
    render();
  }

  function bar(label, value) {
    const fill = h("div", { class: "fill" });
    fill.style.width = `${Math.max(0, Math.min(5, value)) * 20}%`;
    return h("div", { class: "scorebar" }, h("span", {}, `${label} ${value}/5`), h("div", { class: "track" }, fill));
  }

  function render() {
    clear(view);
    liveEl = clockEl = null;
    const q = st.question;
    const err = st.error ? h("div", { class: "status err", role: "alert" }, st.error) : null;

    if (st.phase === "idle") {
      view.append(
        h("div", { class: "chips" }, ...[{ id: "mixed", title: "Mixed" }, ...topics].map((t) =>
          h("button", { class: `chip${t.id === topicId ? " active" : ""}`, onclick: () => { topicId = t.id; store.set("pp_ptopic", topicId); queue = []; render(); } }, t.title))),
        h("p", { class: "muted" }, "A question is read aloud. Answer out loud, like in a real interview, then get scored with tips and a model answer."),
        err,
        h("button", { class: "primary big", id: "start-practice", onclick: nextQuestion }, "Start practice"),
        h("p", { class: "muted small-note" }, "Your voice is sent to your own server for transcription and is not stored."),
      );
      return;
    }

    view.append(h("div", { class: "card qbox" }, h("span", { class: "muted" }, "Question"),
      h("h2", { "data-testid": "practice-question" }, q.question)));
    if (err) view.append(err);

    if (st.phase === "asking") {
      view.append(
        h("button", { class: "primary big", id: "record", onclick: startRecording }, "🎤 Start answering"),
        h("div", { class: "row wrap" },
          h("button", { disabled: !canSpeak(), onclick: () => speak(q.question) }, "🔊 Repeat question"),
          h("button", { onclick: () => { st.problem = ""; st.phase = "typed"; render(); } }, "⌨ Type instead"),
          h("button", { onclick: nextQuestion }, "Skip ›")));
    } else if (st.phase === "recording") {
      clockEl = h("span", { class: "clock", "data-testid": "clock" }, "0:00");
      liveEl = h("div", { class: "live", "data-testid": "live" }, st.transcript || "Listening…");
      view.append(h("div", { class: "row between rec" }, h("span", { class: "dot" }, "● Recording"), clockEl), liveEl,
        h("button", { class: "danger big", id: "stop", onclick: stopRecording }, "⏹ Stop"));
    } else if (st.phase === "finishing") {
      view.append(h("p", { class: "muted" }, "Finishing the transcript…"));
    } else if (st.phase === "typed" || st.phase === "review") {
      const ta = h("textarea", { id: "answer-text", rows: 7, "aria-label": "Your answer", placeholder: "Type your answer here…" });
      ta.value = st.transcript;
      ta.addEventListener("input", () => { st.transcript = ta.value; });
      view.append(
        st.problem ? h("div", { class: "status" }, st.problem) : null,
        h("p", { class: "muted" }, st.phase === "review" ? "Your answer, as heard. Fix any mistakes before scoring." : "Type your answer."),
        ta,
        h("button", { class: "primary big", id: "score", onclick: score }, "Score my answer"),
        h("div", { class: "row wrap" },
          st.phase === "review" ? h("button", { onclick: () => { st.transcript = ""; st.phase = "asking"; render(); } }, "↺ Try again") : null,
          h("button", { onclick: nextQuestion }, "Skip ›")));
    } else if (st.phase === "scoring") {
      view.append(h("p", { class: "muted" }, "Scoring your answer…"));
    } else if (st.phase === "result") {
      const r = st.result;
      const model = h("div", { class: "stack", "data-testid": "model-answer" });
      view.append(
        h("section", { class: "card stack", "data-testid": "score" },
          bar("Structure", r.structure), bar("Relevance", r.relevance), bar("Clarity", r.clarity),
          h("p", { class: "muted", "data-testid": "metrics" },
            `${r.words} words${r.secs ? ` · ${formatClock(r.secs)}` : ""}${r.wpm ? ` · ${r.wpm} wpm` : ""} · ${r.fillers} filler word${r.fillers === 1 ? "" : "s"}`),
          h("ul", { "data-testid": "tips" }, r.tips.map((t) => h("li", {}, t)))),
        h("button", { id: "show-model", onclick: async (ev) => {
          ev.target.disabled = true;
          model.append(h("p", { class: "muted" }, "Writing a model answer…"));
          try { renderAnswer(model, await fetchAnswer(app, q)); } catch (e) { clear(model); model.append(h("div", { class: "status err" }, e.message)); }
        } }, "Show a model answer"),
        model,
        h("div", { class: "row wrap" },
          h("button", { onclick: () => { st.transcript = ""; st.phase = "asking"; render(); } }, "↺ Try again"),
          h("button", { class: "primary", id: "next", onclick: nextQuestion }, "Next question ›")));
    }
    view.append(h("button", { class: "link", onclick: () => { stopAll(); st.phase = "idle"; render(); } }, "End practice"));
  }

  root.append(h("h1", {}, "Practice"), view);
  if (!token()) {
    view.append(h("div", { class: "status err" }, "Add your token in Settings first."));
  } else {
    app.api.topics().then((t) => { topics = t; render(); }).catch((e) => { st.error = e.message; render(); });
  }
  return () => stopAll();
}
