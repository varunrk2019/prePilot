import { Api } from "./api.js";
import { clear, h } from "./h.js";
import { historyScreen } from "./screens/history.js";
import { practiceScreen } from "./screens/practice.js";
import { resumeScreen } from "./screens/resume.js";
import { settingsScreen } from "./screens/settings.js";
import { studyScreen } from "./screens/study.js";
import * as store from "./store.js";

const TABS = [
  ["study", "Study", "📚", studyScreen],
  ["practice", "Practice", "🎤", practiceScreen],
  ["resume", "Résumé", "📄", resumeScreen],
  ["history", "History", "🕘", historyScreen],
  ["settings", "Settings", "⚙️", settingsScreen],
];

const app = {
  api: null,
  refreshApi() {
    const t = store.get("pp_token", "");
    this.api = t ? new Api(location.origin, t) : null;
  },
};

const screenEl = document.getElementById("screen");
const nav = document.getElementById("nav");
const banner = document.getElementById("offline");
let dispose = () => {};
let current = null;

function go(tab) {
  const known = TABS.find((t) => t[0] === tab) ? tab : "study";
  const noToken = !app.api;
  const target = noToken ? "settings" : known;
  dispose();
  clear(screenEl);
  if (noToken) {
    screenEl.append(h("div", { class: "status err", role: "alert", "data-testid": "need-token" },
      "Welcome. Paste your token below first (APP_SECRET from the .env file on your Mac)."));
  }
  const screen = TABS.find((t) => t[0] === target)[3];
  dispose = screen(screenEl, app) || (() => {});
  current = target;
  store.set("pp_tab", target);
  for (const b of nav.querySelectorAll("button")) b.setAttribute("aria-current", String(b.dataset.tab === target));
  window.scrollTo(0, 0);
}
app.go = go;

for (const [id, label, icon] of TABS) {
  nav.append(h("button", { "data-tab": id, "aria-label": label, onclick: () => go(id) },
    h("span", { class: "ico", "aria-hidden": "true" }, icon), h("span", { class: "lbl" }, label)));
}

function syncOnline() {
  banner.hidden = navigator.onLine;
}
window.addEventListener("online", syncOnline);
window.addEventListener("offline", syncOnline);
syncOnline();

app.refreshApi();
go(app.api ? store.get("pp_tab", "study") : "settings");

if ("serviceWorker" in navigator) {
  navigator.serviceWorker.register("sw.js", { scope: "./" }).catch(() => { /* the app still works online */ });
}
export { current };
