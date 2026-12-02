// Records a scripted walk-through of the whole product: real backend + real built UI in headless
// Chromium (fake microphone). Speech and answers are stand-ins (see backend/scripts/demo_server.py).
// Run: node e2e/demo.cjs [outDir]   (needs: backend venv, `npm run build` in desktop, Playwright)
const { spawn } = require("node:child_process");
const fs = require("node:fs");
const path = require("node:path");
const { chromium } = require("playwright");

const ROOT = path.resolve(__dirname, "..");
const OUT = path.resolve(process.argv[2] || path.join(ROOT, "demo-output"));
const DB = "/tmp/preppilot-demo.db";
fs.mkdirSync(OUT, { recursive: true });
try { fs.rmSync(DB, { force: true }); } catch {}

const procs = [];
const start = (cmd, args, opts) => {
  const p = spawn(cmd, args, { ...opts, stdio: "ignore" });
  procs.push(p);
  return p;
};
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
async function waitFor(url, ms = 25000) {
  const t0 = Date.now();
  while (Date.now() - t0 < ms) {
    try { if ((await fetch(url)).ok) return true; } catch {}
    await sleep(300);
  }
  return false;
}

const RESUME = `Priya Sharma: Backend engineer, 5 years.

Acme Payments (2021-2025): Led migration of 12 services to Kafka, cutting p99 latency from 800ms to 300ms.
Mentored 4 engineers. Built payment APIs in Python and FastAPI on Postgres. On-call for 2 years.

Beta Labs (2019-2021): Built a React dashboard used by 30 ops staff. Wrote CI pipelines in GitHub Actions.

Skills: Python, Postgres, Kafka, Docker, FastAPI, React. Education: B.Tech, IIT Madras.`;

(async () => {
  start(path.join(ROOT, "backend/.venv/bin/python"), ["scripts/demo_server.py", "--db", `sqlite:///${DB}`], { cwd: path.join(ROOT, "backend") });
  start(path.join(ROOT, "desktop/node_modules/.bin/vite"), ["preview", "--port", "5180", "--strictPort"], { cwd: path.join(ROOT, "desktop") });
  if (!(await waitFor("http://localhost:8787/health")) || !(await waitFor("http://localhost:5180/"))) {
    throw new Error("servers did not start");
  }

  const W = 600, H = 860;
  const browser = await chromium.launch({
    args: ["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream", "--auto-select-desktop-capture-source=Entire screen"],
  });
  const ctx = await browser.newContext({
    permissions: ["microphone"], viewport: { width: W, height: H },
    recordVideo: { dir: OUT, size: { width: W, height: H } },
  });
  const page = await ctx.newPage();
  page.on("dialog", (d) => d.accept());

  const caption = async (text) => {
    await page.evaluate((t) => {
      let bar = document.getElementById("demo-caption");
      if (!bar) {
        bar = document.createElement("div");
        bar.id = "demo-caption";
        bar.style.cssText = "position:fixed;left:0;right:0;bottom:0;height:64px;display:flex;align-items:center;padding:0 14px;" +
          "background:#0a3d33;color:#e8fff7;font:600 15px/1.25 -apple-system,system-ui,sans-serif;border-top:2px solid #2fbf9b;z-index:99999";
        document.body.appendChild(bar);
        document.getElementById("root").style.height = "calc(100% - 64px)";
      }
      bar.textContent = t;
    }, text);
  };
  let shot = 0;
  const snap = async (name) => page.screenshot({ path: path.join(OUT, `${String(++shot).padStart(2, "0")}-${name}.png`) });
  const typeSlow = async (loc, text, delay = 35) => { await loc.click(); await page.keyboard.type(text, { delay }); };

  await page.goto("http://localhost:5180/");
  // The latency readouts in this recording come from scripted stand-ins, so they would mislead: hide
  // them (after the page has loaded, or the navigation wipes the style).
  await page.addStyleTag({ content: "footer span:not(.muted){display:none !important}" });
  await caption("Demo: real server + real UI. Speech and AI answers are scripted stand-ins (no API keys here).");
  await sleep(3500);
  await page.getByRole("button", { name: "I understand" }).click();
  await caption("1. First launch shows a consent notice: tell people about transcription, follow employer rules.");
  await sleep(2500);

  // --- setup
  await caption("2. Set up: role, company, and upload your résumé.");
  await page.getByRole("button", { name: "Settings" }).click();
  await typeSlow(page.getByLabel("Role"), "Senior Backend Engineer");
  await typeSlow(page.getByLabel("Company"), "Acme AI");
  await page.locator("input[type=file]").setInputFiles({ name: "priya-resume.txt", mimeType: "text/plain", buffer: Buffer.from(RESUME) });
  await page.getByText(/Resume saved/).waitFor({ timeout: 8000 });
  await sleep(1800);
  await snap("setup");
  await page.getByRole("button", { name: "Settings" }).click();

  // --- résumé prep
  await caption("3. Résumé prep: the tool predicts follow-up questions and asks for details only you know.");
  await page.getByRole("button", { name: "Résumé prep" }).click();
  await page.getByRole("button", { name: "Analyse my résumé" }).click();
  await page.getByTestId("dive-point").first().waitFor({ timeout: 10000 });
  await sleep(2500);
  await typeSlow(page.getByPlaceholder(/Your role, numbers/),
    "I was the tech lead. Hardest bug: partition rebalancing storms when consumers restarted together. Fixed with static membership and cooperative rebalancing.", 18);
  await page.getByRole("button", { name: "Save my details" }).click();
  await page.getByTestId("dive-saved").waitFor({ timeout: 5000 });
  await caption("Saved: these details are now searchable and used in live answers.");
  await sleep(2500);
  await snap("resume-prep");
  await page.getByRole("button", { name: "Live", exact: true }).click();

  // --- live interview
  await caption("4. Start: the app listens. Interviewer audio -> transcript -> question detected -> answer streams.");
  await page.getByRole("button", { name: "Start" }).click();
  await page.getByRole("button", { name: "Stop" }).waitFor({ timeout: 8000 });

  const stage = async (marker, label, name, extraWait = 3500, warn = false) => {
    await page.getByText(marker, { exact: false }).first().waitFor({ timeout: 40000 });
    await page.waitForFunction(() => !document.querySelector(".cursor"), null, { timeout: 40000 }).catch(() => {});
    if (warn) await page.getByTestId("answer-warning").waitFor({ timeout: 8000 });
    await caption(label);
    await sleep(extraWait);
    await snap(name);
  };
  await stage("12 services onto Kafka", "Question 1 about your résumé: answer uses YOUR facts (12 services, 800ms to 300ms, your saved details).", "q1-resume", 5000);
  await stage("building blocks", "Question 2 (AI): tagged AI, strong model, LangChain/LangGraph notes added, spoken style.", "q2-ai", 5000);
  await stage("array of buckets", "Question 3 (Java): same flow, answered like you would say it aloud.", "q3-java", 5000);
  await stage("token bucket per client", "Question 4 (system design): talk-through with trade-offs.", "q4-design", 5000);
  await stage("40% at Globex", "Question 5: deliberately INVENTED answer. The safety net flags numbers and names not in your résumé.", "q5-warning", 6500, true);

  // --- manual question
  await caption("5. You can also type a question any time (or press the Answer button / hotkey).");
  await typeSlow(page.locator(".chat input"), "How do AI agents work?", 50);
  await page.locator(".chat input").press("Enter");
  await page.getByText("LLM in a loop", { exact: false }).first().waitFor({ timeout: 20000 });
  await page.waitForFunction(() => !document.querySelector(".cursor"), null, { timeout: 20000 }).catch(() => {});
  await sleep(4500);
  await snap("manual-question");
  await page.getByRole("button", { name: "Stop" }).click();

  // --- history
  await caption("6. History: every session is saved. Open it, summarise it, or delete it.");
  await page.getByRole("button", { name: "History", exact: true }).click();
  await page.locator(".session-row").first().click();
  await sleep(1500);
  await page.getByRole("button", { name: "Summarise" }).click();
  await page.getByText(/Strong points/).waitFor({ timeout: 8000 });
  await sleep(3000);
  await snap("history");

  // --- mock interview
  await caption("7. Mock interview: the AI asks, you answer, and it scores structure, relevance and clarity.");
  await page.getByRole("button", { name: "Mock interview" }).click();
  await page.getByRole("button", { name: "Start mock interview" }).click();
  await page.getByTestId("mock-question").waitFor({ timeout: 8000 });
  await sleep(1500);
  await typeSlow(page.getByPlaceholder("Type your answer…"), "I led a Kafka migration of 12 services and cut p99 latency from 800ms to 300ms.", 25);
  await page.getByRole("button", { name: "Score my answer" }).click();
  await page.getByTestId("mock-score").waitFor({ timeout: 8000 });
  await sleep(3500);
  await snap("mock");
  await caption("End of demo. Real keys + your Mac are the remaining steps: scripts/setup_mac.sh");
  await sleep(3000);

  const video = page.video();
  await ctx.close();
  const vp = await video.path();
  fs.renameSync(vp, path.join(OUT, "preppilot-demo.webm"));
  await browser.close();
  console.log("done:", OUT);
})()
  .catch((e) => { console.error("DEMO FAILED:", String(e).split("\n").slice(0, 3).join(" | ")); process.exitCode = 1; })
  .finally(() => { procs.forEach((p) => p.kill()); setTimeout(() => process.exit(process.exitCode || 0), 500); });
