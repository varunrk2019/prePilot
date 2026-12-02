// End-to-end check: real backend process + real built UI in headless Chromium with a fake mic.
// Run: node e2e/e2e.cjs   (needs: backend venv installed, desktop built, Playwright's Chromium)
const { spawn } = require("node:child_process");
const fs = require("node:fs");
const path = require("node:path");
const { chromium } = require("playwright");

const ROOT = path.resolve(__dirname, "..");
const DB = "/tmp/preppilot-e2e.db";
const results = [];
const procs = [];
let page;

function check(name, ok, extra = "") {
  results.push({ name, ok: !!ok, extra });
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${extra ? "  — " + extra : ""}`);
}
function start(cmd, args, opts) {
  const p = spawn(cmd, args, { ...opts, stdio: ["ignore", "pipe", "pipe"] });
  p.out = "";
  p.stdout.on("data", (d) => (p.out += d));
  p.stderr.on("data", (d) => (p.out += d));
  procs.push(p);
  return p;
}
async function waitFor(url, ms = 20000) {
  const t0 = Date.now();
  while (Date.now() - t0 < ms) {
    try { if ((await fetch(url)).ok) return true; } catch {}
    await new Promise((r) => setTimeout(r, 300));
  }
  return false;
}
const txt = (sel) => page.locator(sel).first().innerText().catch(() => "");

(async () => {
  try { fs.rmSync(DB, { force: true }); } catch {}
  start(path.join(ROOT, "backend/.venv/bin/uvicorn"), ["app.main:app", "--port", "8787"], {
    cwd: path.join(ROOT, "backend"),
    env: { ...process.env, STT_PROVIDER: "fake", LLM_PROVIDER: "fake", DATABASE_URL: `sqlite:///${DB}`,
           APP_SECRET: "dev-secret-change-me", FREE_SESSIONS: "10" },
  });
  start(path.join(ROOT, "desktop/node_modules/.bin/vite"), ["preview", "--port", "5180", "--strictPort"], {
    cwd: path.join(ROOT, "desktop"),
  });
  check("backend /health up", await waitFor("http://localhost:8787/health"));
  check("renderer served", await waitFor("http://localhost:5180/"));

  // --- raw API checks against the live server ---
  const noAuth = await fetch("http://localhost:8787/sessions");
  check("REST rejects missing token (401)", noAuth.status === 401);
  const png1px = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==";
  const vis = await fetch("http://localhost:8787/vision/answer", {
    method: "POST", headers: { Authorization: "Bearer dev-secret-change-me", "Content-Type": "application/json" },
    body: JSON.stringify({ image_b64: png1px, language: "Python" }),
  });
  const visJson = await vis.json();
  check("vision endpoint answers a screenshot", vis.ok && /hash map/i.test(visJson.text), visJson.text);

  const browser = await chromium.launch({
    args: ["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream",
           "--auto-select-desktop-capture-source=Entire screen"],
  });
  const ctx = await browser.newContext({ permissions: ["microphone"], viewport: { width: 520, height: 760 } });
  page = await ctx.newPage();
  page.on("dialog", (d) => d.accept());
  const consoleErrors = [];
  page.on("pageerror", (e) => consoleErrors.push(String(e)));

  await page.goto("http://localhost:5180/");
  check("consent screen shown first", await page.getByText("Before you start").isVisible());
  await page.getByRole("button", { name: "I understand" }).click();
  check("main UI shown after consent", await page.getByRole("button", { name: "Start" }).isVisible());

  // --- settings + resume upload ---
  await page.getByRole("button", { name: "Settings" }).click();
  await page.getByLabel("Role").fill("Software Engineer");
  await page.getByLabel("Company").fill("Acme");
  await page.locator('input[type=file]').setInputFiles({
    name: "cv.txt", mimeType: "text/plain", buffer: Buffer.from("Led a Kafka migration at Acme.\n\nLoves hiking."),
  });
  await page.getByText("Resume saved: cv.txt").waitFor({ timeout: 8000 }).catch(() => {});
  check("resume upload works", (await txt(".status")).includes("Resume saved: cv.txt"), await txt(".status"));
  await page.getByRole("button", { name: "Check usage" }).click();
  await page.getByText(/free sessions left/).waitFor({ timeout: 5000 }).catch(() => {});
  check("billing status shown", /10 free sessions left/.test(await page.locator(".settings").innerText()));

  // --- wrong token is reported clearly ---
  await page.getByLabel("Token (APP_SECRET)").fill("wrong");
  await page.getByRole("button", { name: "Start" }).click();
  await page.getByText(/Wrong token/).waitFor({ timeout: 5000 }).catch(() => {});
  check("wrong token gives clear error", (await txt(".status")).includes("Wrong token"));
  await page.getByLabel("Token (APP_SECRET)").fill("dev-secret-change-me");
  await page.getByRole("button", { name: "Settings" }).click(); // close settings

  // --- résumé prep: analyse, follow-ups, save my details ---
  await page.getByRole("button", { name: "Résumé prep" }).click();
  await page.getByRole("button", { name: "Analyse my résumé" }).click();
  await page.getByTestId("dive-point").first().waitFor({ timeout: 8000 }).catch(() => {});
  const dive = await txt("[data-testid=dive-point]");
  check("résumé analysis lists points and likely follow-ups", /Kafka migration/.test(dive) && /Why Kafka over RabbitMQ\?/.test(dive), dive.split("\n")[0]);
  check("it asks for the details missing from the résumé", /exact role/.test(dive));
  await page.getByPlaceholder(/Your role, numbers/).fill("I was the tech lead. 12 services moved. Hardest bug: rebalancing storms.");
  await page.getByRole("button", { name: "Save my details" }).click();
  await page.getByTestId("dive-saved").waitFor({ timeout: 5000 }).catch(() => {});
  check("saving my details confirms it is used in live answers", await page.getByTestId("dive-saved").isVisible());
  const docs = await (await fetch("http://localhost:8787/documents", { headers: { Authorization: "Bearer dev-secret-change-me" } })).json();
  check("the saved details are stored as a searchable document", docs.some((d) => d.kind === "facts" && d.chars > 40), JSON.stringify(docs.map((d) => d.kind)));
  await page.getByRole("button", { name: "Live", exact: true }).click();

  // --- live session: fake mic -> PCM -> WS -> fake STT ---
  await page.getByRole("button", { name: "Start" }).click();
  await page.getByRole("button", { name: "Stop" }).waitFor({ timeout: 8000 });
  check("session starts (Stop button shown)", true);
  await page.locator(".transcript .user").first().waitFor({ timeout: 15000 }).catch(() => {});
  const line = await txt(".transcript .user");
  check("mic audio reaches backend and transcript appears", /You:/.test(line), line);
  // Interviewer path (headless Chromium supplies fake system audio): audio -> STT -> question
  // detection -> automatic streamed answer, with no typing.
  await page.locator(".question").first().waitFor({ timeout: 15000 }).catch(() => {});
  const q = await txt(".question");
  check("interviewer audio -> question detected and classified", /BEHAVIORAL/i.test(q), q.replace(/\n/g, " "));
  await page.getByText("Sure. Here is a short answer.").waitFor({ timeout: 8000 }).catch(() => {});
  check("detected question is answered automatically", (await txt(".answer")).includes("Sure. Here is a short answer."));
  await page.getByRole("button", { name: "Answer last question" }).click();
  await page.waitForTimeout(500);
  check("Answer button re-answers the last interviewer question", !(await txt(".status")).includes("No interviewer question") && (await txt(".answer")).includes("Sure."));
  check("no capture errors reported", (await txt(".status")) === "", await txt(".status"));

  // --- manual question -> streamed answer ---
  await page.locator(".chat input").fill("Explain what a mutex is");
  await page.locator(".chat input").press("Enter");
  await page.getByText("Sure. Here is a short answer.").waitFor({ timeout: 8000 }).catch(() => {});
  check("manual question streams an answer", (await txt(".answer")).includes("Sure. Here is a short answer."));
  check("latency readout shown", /question to first token: \d+ ms/.test(await page.locator("footer").innerText()));
  await page.screenshot({ path: "/tmp/preppilot-e2e-live.png" });

  // --- screenshot button without Electron ---
  await page.getByRole("button", { name: /Screenshot answer/ }).click();
  check("screenshot button explains it needs the desktop app", (await txt(".status")).includes("desktop app"));

  await page.getByRole("button", { name: "Stop" }).click();
  check("stop ends the session", await page.getByRole("button", { name: "Start" }).isVisible());

  // --- history: persisted transcript, summary, delete ---
  await page.getByRole("button", { name: "History", exact: true }).click();
  const row = page.locator(".session-row").first();
  await row.waitFor({ timeout: 5000 });
  check("session saved in history", /Software Engineer @ Acme/.test(await row.innerText()), await row.innerText());
  await row.click();
  await page.getByRole("button", { name: "Summarise" }).waitFor();
  const hist = await page.locator(".tab.history").innerText();
  check("history shows transcript and the answer", /You:|user:/i.test(hist) && hist.includes("Explain what a mutex is"));
  await page.getByRole("button", { name: "Summarise" }).click();
  await page.getByText(/Strong points/).waitFor({ timeout: 5000 }).catch(() => {});
  check("summary generated and stored", /Strong points/.test(await page.locator(".tab.history").innerText()));
  await page.getByRole("button", { name: "Delete" }).click();
  await page.getByText("No sessions yet.").waitFor({ timeout: 5000 }).catch(() => {});
  check("delete removes the session", await page.getByText("No sessions yet.").isVisible());

  // --- mock interview ---
  await page.getByRole("button", { name: "Mock interview" }).click();
  await page.getByRole("button", { name: "Start mock interview" }).click();
  await page.getByTestId("mock-question").waitFor({ timeout: 5000 }).catch(() => {});
  check("mock interview asks a question", /challenging project/.test(await txt('[data-testid=mock-question]')));
  await page.getByPlaceholder("Type your answer…").fill("I led a migration and cut latency by 40%.");
  await page.getByRole("button", { name: "Score my answer" }).click();
  await page.getByTestId("mock-score").waitFor({ timeout: 5000 }).catch(() => {});
  const score = await txt("[data-testid=mock-score]");
  check("mock answer is scored with tips", /Structure 4\/5/.test(score) && /Lead with the result/.test(score), score.replace(/\n/g, " "));

  check("no uncaught page errors", consoleErrors.length === 0, consoleErrors.join(" | "));
  await browser.close();
})()
  .catch((e) => check("e2e script ran to completion", false, String(e).split("\n")[0]))
  .finally(() => {
    procs.forEach((p) => p.kill());
    const failed = results.filter((r) => !r.ok);
    console.log(`\n${results.length - failed.length}/${results.length} checks passed`);
    if (failed.length) console.log("Backend log tail:\n" + (procs[0]?.out || "").split("\n").slice(-15).join("\n"));
    process.exit(failed.length ? 1 : 0);
  });
