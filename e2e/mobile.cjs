// End-to-end test of the phone app: real backend (fake speech + AI) + the real app in a headless
// Chromium that looks like a Samsung S24 Ultra (412x915 CSS px, touch, Android Chrome), fake microphone.
// Run: node e2e/mobile.cjs [screenshotDir]
const { spawn } = require("node:child_process");
const fs = require("node:fs");
const path = require("node:path");
const { chromium } = require("playwright");

const ROOT = path.resolve(__dirname, "..");
const OUT = path.resolve(process.argv[2] || path.join(ROOT, "mobile-output"));
const DB = "/tmp/preppilot-mobile-e2e.db";
const BASE = "http://localhost:8787";
const TOKEN = "dev-secret-change-me";
fs.mkdirSync(OUT, { recursive: true });
try { fs.rmSync(DB, { force: true }); } catch {}

const results = [];
function check(name, ok, extra = "") {
  results.push({ name, ok: !!ok });
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${extra ? "  — " + extra : ""}`);
}
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
async function waitFor(url, ms = 25000) {
  const t0 = Date.now();
  while (Date.now() - t0 < ms) {
    try { if ((await fetch(url)).ok) return true; } catch {}
    await sleep(300);
  }
  return false;
}

const RESUME = "Priya Sharma: Backend engineer, 5 years.\n\nAcme Payments (2021-2025): Led migration of 12 services to Kafka, cutting p99 latency from 800ms to 300ms. Mentored 4 engineers.\n\nSkills: Python, Postgres, Kafka.";

let server;
let server2;
(async () => {
  server = spawn(path.join(ROOT, "backend/.venv/bin/uvicorn"), ["app.main:app", "--port", "8787", "--log-level", "warning"], {
    cwd: path.join(ROOT, "backend"), stdio: "ignore",
    env: { ...process.env, STT_PROVIDER: "fake", LLM_PROVIDER: "fake", DATABASE_URL: `sqlite:///${DB}`, APP_SECRET: TOKEN },
  });
  server2 = spawn(path.join(ROOT, "backend/.venv/bin/uvicorn"), ["app.main:app", "--host", "0.0.0.0", "--port", "8788", "--log-level", "warning"], {
    cwd: path.join(ROOT, "backend"), stdio: "ignore",
    env: { ...process.env, STT_PROVIDER: "deepgram", DEEPGRAM_API_KEY: "", LLM_PROVIDER: "fake", DATABASE_URL: `sqlite:///${DB}2`, APP_SECRET: TOKEN },
  });
  check("server up", await waitFor(`${BASE}/health`) && await waitFor("http://localhost:8788/health"));

  const browser = await chromium.launch({ args: ["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"] });
  const ctx = await browser.newContext({
    viewport: { width: 412, height: 915 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true,
    userAgent: "Mozilla/5.0 (Linux; Android 14; SM-S928B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36",
    permissions: ["microphone"],
  });
  const page = await ctx.newPage();
  const problems = [];
  page.on("pageerror", (e) => problems.push("pageerror: " + e));
  // Browser-level "Failed to load resource" lines come from the deliberate wrong-token and offline checks.
  page.on("console", (m) => { if (m.type() === "error" && !/Failed to load resource/.test(m.text())) problems.push("console: " + m.text()); });
  page.on("dialog", (d) => d.accept());
  const shot = (name) => page.screenshot({ path: path.join(OUT, `${name}.png`) });
  const txt = (sel) => page.locator(sel).first().innerText().catch(() => "");
  const tap = (loc) => loc.tap();
  const tab = (name) => tap(page.locator(`nav button[data-tab=${name}]`));

  // ---------- first launch ----------
  await page.goto(`${BASE}/`); // root redirects to the app
  check("root redirects to /m/", page.url().endsWith("/m/"), page.url());
  check("first launch asks for the token", /Paste your token/.test(await txt("[data-testid=need-token]")));
  check("no horizontal scrolling at 412px", await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth));
  await shot("01-first-launch");

  // ---------- connect ----------
  await page.locator("#token").fill("wrong");
  await tap(page.locator("#save-conn"));
  await page.getByText(/Wrong token/).waitFor({ timeout: 5000 }).catch(() => {});
  check("a wrong token is explained", /Wrong token/.test(await txt("[data-testid=settings-status]")));
  await page.locator("#token").fill(TOKEN);
  await tap(page.locator("#save-conn"));
  await page.getByText(/Connected\./).waitFor({ timeout: 5000 }).catch(() => {});
  check("the right token connects", /Connected\./.test(await txt("[data-testid=settings-status]")), await txt("[data-testid=settings-status]"));
  check("the welcome banner goes away once connected", (await page.locator("[data-testid=need-token]").count()) === 0);

  // ---------- profile + résumé ----------
  await page.locator("#role").fill("Senior Backend Engineer");
  await page.locator("#company").fill("Acme AI");
  await page.locator("#jd").fill("We build agent platforms with LangGraph and Kafka.");
  await tap(page.locator("#save-profile"));
  await page.locator("#resume-file").setInputFiles({ name: "priya.txt", mimeType: "text/plain", buffer: Buffer.from(RESUME) });
  await page.getByText(/Résumé saved/).waitFor({ timeout: 8000 }).catch(() => {});
  check("résumé upload works", /Résumé saved: priya\.txt/.test(await txt("[data-testid=settings-status]")), await txt("[data-testid=settings-status]"));
  await page.getByText(/resume: priya\.txt/).waitFor({ timeout: 5000 }).catch(() => {});
  check("uploaded résumé is listed", /resume: priya\.txt/.test(await page.locator("#screen").innerText()));
  await shot("02-settings");

  // ---------- study ----------
  await tab("study");
  await page.locator("[data-testid=question]").first().waitFor({ timeout: 8000 });
  const nTopics = await page.locator(".chip").count();
  const nQ = await page.locator("[data-testid=question]").count();
  check("study shows the topics and questions", nTopics >= 7 && nQ >= 6, `${nTopics} topics, ${nQ} questions`);
  await tap(page.locator("[data-testid=question]").first());
  await page.locator("[data-testid=answer-text]").waitFor({ timeout: 10000 });
  check("tapping a question shows a written answer", (await txt("[data-testid=answer-text]")).length > 10, await txt("[data-testid=sheet-question]"));
  await shot("03-study-answer");
  await tap(page.getByRole("button", { name: /Mark as known/ }));
  await tap(page.getByRole("button", { name: "Next ›" }));
  await page.locator("[data-testid=answer-text]").waitFor({ timeout: 10000 });
  check("next question loads another answer", true);
  await tap(page.getByRole("button", { name: "Close" }));
  check("known questions are counted", /1 of \d+ marked as known/.test(await txt("[data-testid=progress]")), await txt("[data-testid=progress]"));
  await tap(page.locator(".chip", { hasText: "Behavioral" }));
  await page.waitForTimeout(600);
  await tap(page.locator("[data-testid=question]", { hasText: "Tell me about yourself" }));
  await page.locator("[data-testid=answer-text]").waitFor({ timeout: 10000 });
  check("behavioral answers load too", (await txt("[data-testid=answer-text]")).length > 10);
  await tap(page.getByRole("button", { name: "Close" }));

  // ---------- résumé prep ----------
  await tab("resume");
  await tap(page.locator("#analyse"));
  await page.locator("[data-testid=dive-point]").first().waitFor({ timeout: 10000 });
  const dive = await txt("[data-testid=dive-point]");
  check("résumé prep lists follow-ups and missing details", /Why Kafka over RabbitMQ\?/.test(dive) && /exact role/.test(dive));
  await page.locator("[data-testid=details]").first().fill("I was the tech lead. Hardest bug: partition rebalancing storms.");
  await tap(page.getByRole("button", { name: "Save my details" }));
  await page.locator("[data-testid=saved]").getByText(/Saved/).waitFor({ timeout: 5000 }).catch(() => {});
  check("saving details is confirmed", /Saved/.test(await txt("[data-testid=saved]")));
  await shot("04-resume-prep");

  // ---------- voice practice ----------
  await tab("practice");
  await tap(page.locator("#start-practice"));
  await page.locator("[data-testid=practice-question]").waitFor({ timeout: 8000 });
  const question = await txt("[data-testid=practice-question]");
  check("practice asks a question", question.length > 10, question);
  await tap(page.locator("#record"));
  await page.locator("[data-testid=live]").waitFor({ timeout: 8000 });
  check("recording starts (clock + live transcript)", (await txt("[data-testid=clock]")).includes(":"));
  await page.waitForTimeout(4500);
  await shot("05-recording");
  await tap(page.locator("#stop"));
  await page.locator("#answer-text").waitFor({ timeout: 10000 });
  const heard = await page.locator("#answer-text").inputValue();
  check("your voice is transcribed", heard.length > 10, heard.slice(0, 70));
  await tap(page.locator("#score"));
  await page.locator("[data-testid=score]").waitFor({ timeout: 10000 });
  const scoreTxt = await txt("[data-testid=score]");
  check("the answer is scored with tips", /Structure 4\/5/.test(scoreTxt) && /Lead with the result/.test(scoreTxt), scoreTxt.replace(/\n/g, " ").slice(0, 90));
  check("speaking metrics are shown", /\d+ words/.test(await txt("[data-testid=metrics]")), await txt("[data-testid=metrics]"));
  await tap(page.locator("#show-model"));
  await page.locator("[data-testid=model-answer] [data-testid=answer-text]").waitFor({ timeout: 10000 });
  check("a model answer is available", true);
  await shot("06-practice-result");
  await tap(page.locator("#next"));
  await page.locator("#record").waitFor({ timeout: 8000 });
  check("next question works", (await txt("[data-testid=practice-question]")) !== "");

  // typed fallback
  await tap(page.getByRole("button", { name: /Type instead/ }));
  await page.locator("#answer-text").fill("I led a Kafka migration of 12 services and cut p99 latency from 800ms to 300ms.");
  await tap(page.locator("#score"));
  await page.locator("[data-testid=score]").waitFor({ timeout: 10000 });
  check("typed answers can be scored too", true);
  await tap(page.getByRole("button", { name: "End practice" }));

  // timed round with a follow-up and a report
  await tap(page.locator("[data-round='5']"));
  await tap(page.locator("#start-practice"));
  await page.locator("[data-testid=practice-question]").waitFor({ timeout: 8000 });
  check("a round shows its progress", /Question 1 of 5/.test(await txt("[data-testid=q-label]")), await txt("[data-testid=q-label]"));
  await tap(page.getByRole("button", { name: /Type instead/ }));
  await page.locator("#answer-text").fill("I led a Kafka migration of 12 services and cut p99 latency from 800ms to 300ms.");
  await tap(page.locator("#score"));
  await page.locator("[data-testid=score]").waitFor({ timeout: 10000 });
  await tap(page.locator("#followup"));
  await page.locator("#record").waitFor({ timeout: 10000 });
  check("the interviewer asks a follow-up", /follow-up/.test(await txt("[data-testid=q-label]")), await txt("[data-testid=practice-question]"));
  await tap(page.getByRole("button", { name: /Type instead/ }));
  await page.locator("#answer-text").fill("The cache went stale because invalidation raced with writes, so I added versioned keys.");
  await tap(page.locator("#score"));
  await page.locator("[data-testid=score]").waitFor({ timeout: 10000 });
  await tap(page.locator("#next"));
  for (let i = 0; i < 4; i++) {
    await page.locator("#record").waitFor({ timeout: 8000 });
    await tap(page.getByRole("button", { name: /Skip/ }));
  }
  await page.locator("[data-testid=report]").waitFor({ timeout: 8000 });
  check("the round report summarises the scored answers", /2 answers scored/.test(await txt("[data-testid=report-summary]")), await txt("[data-testid=report-summary]"));
  await shot("07-round-report");
  await tap(page.locator("#again"));
  await page.locator("#start-practice").waitFor({ timeout: 5000 });

  // hands-free voice mode: asks, listens, stops by itself, scores, carries on
  await page.evaluate(() => localStorage.setItem("pp_vad", JSON.stringify({ maxMs: 4000 })));
  await tap(page.locator("#start-voice"));
  await page.locator("[data-testid=voice-status]").waitFor({ timeout: 8000 });
  check("voice mode starts and says it is on", /Voice mode is on/.test(await txt("[data-testid=voice-status]")));
  await page.locator("#stop").waitFor({ timeout: 30000 });
  check("voice mode opens the microphone by itself after the question", true);
  await page.locator("[data-testid=score]").waitFor({ timeout: 40000 });
  check("voice mode stops listening on its own and scores the answer", /Structure \d\/5/.test(await txt("[data-testid=score]")));
  await tap(page.locator("#stop-voice"));
  await page.locator("#record").waitFor({ timeout: 8000 });
  check("stopping voice mode returns to tap-to-answer", (await page.locator("#stop-voice").count()) === 0);
  await page.evaluate(() => localStorage.removeItem("pp_vad"));
  await tap(page.getByRole("button", { name: "End practice" }));

  // ---------- history ----------
  await tab("history");
  await page.getByText(/No sessions yet/).waitFor({ timeout: 5000 }).catch(() => {});
  check("history shows an empty state", /No sessions yet/.test(await txt("#screen")));

  // ---------- touch targets and layout on every screen ----------
  const small = [];
  for (const t of ["study", "practice", "resume", "history", "settings"]) {
    await tab(t);
    await page.waitForTimeout(500);
    const sizes = await page.evaluate(() => [...document.querySelectorAll("button, input, select, textarea")].filter((e) => e.offsetParent !== null)
      .map((e) => { const r = e.getBoundingClientRect(); return { n: (e.getAttribute("aria-label") || e.textContent || e.id || e.tagName).trim().slice(0, 24), w: Math.round(r.width), h: Math.round(r.height) }; })
      .filter((x) => x.h < 44 && x.n !== ""));
    sizes.forEach((s) => small.push(`${t}: ${s.n} ${s.w}x${s.h}`));
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1);
    if (overflow) small.push(`${t}: horizontal overflow`);
  }
  check("every tap target is at least 44px tall and nothing overflows", small.length === 0, small.join(" | "));

  // ---------- install + offline ----------
  await page.goto(`${BASE}/m/`);
  const sw = await page.evaluate(async () => { const r = await navigator.serviceWorker.ready; return !!r.active; });
  check("service worker is active", sw);
  const cached = await page.evaluate(async () => { const c = await caches.open("preppilot-m-v3"); return (await c.keys()).length; });
  check("app shell is cached for offline use", cached >= 15, `${cached} files`);
  const manifest = await page.evaluate(async () => (await fetch("manifest.webmanifest")).json());
  check("manifest is installable (standalone, icons)", manifest.display === "standalone" && manifest.icons.length >= 2);
  await ctx.setOffline(true);
  await page.reload();
  await page.locator("nav").waitFor({ timeout: 8000 });
  check("opens offline from the cache", (await page.title()) === "PrepPilot");
  check("shows an offline notice", await page.locator("#offline").isVisible());
  await shot("07-offline");
  await ctx.setOffline(false);

  // ---------- failure paths: speech-to-text not configured; page not secure ----------
  const seed = async (origin) => {
    await page.goto(`${origin}/m/`);
    await page.evaluate((t) => { localStorage.setItem("pp_token", JSON.stringify(t)); }, TOKEN);
    await page.goto(`${origin}/m/`);
  };
  await seed("http://localhost:8788");
  await tab("practice");
  await tap(page.locator("#start-practice"));
  await tap(page.locator("#record"));
  await page.locator("#answer-text").waitFor({ timeout: 10000 });
  const why = await txt("#screen .status");
  check("a server without speech-to-text explains itself and falls back to typing", /DEEPGRAM_API_KEY/.test(why) && /type your answer/i.test(why), why.slice(0, 90));
  await shot("08-no-stt");
  const lan = require("node:os").networkInterfaces();
  const ip = Object.values(lan).flat().find((i) => i && i.family === "IPv4" && !i.internal)?.address;
  if (ip) {
    await seed(`http://${ip}:8788`);
    check("plain-http LAN address is not a secure page (as on a real phone)", await page.evaluate(() => !window.isSecureContext));
    await tab("practice");
    await tap(page.locator("#start-practice"));
    await tap(page.locator("#record"));
    await page.locator("#answer-text").waitFor({ timeout: 10000 });
    const help = await txt("#screen .status");
    check("an insecure page explains how to enable the microphone", /secure pages/.test(help) && /adb reverse/.test(help), help.slice(0, 80));
    await shot("09-insecure");
  } else {
    console.log("SKIP  no LAN address in this sandbox for the insecure-page check");
  }

  check("no script errors or console errors", problems.length === 0, problems.slice(0, 3).join(" | "));
  await browser.close();
})()
  .catch((e) => check("e2e ran to completion", false, String(e).split("\n").slice(0, 2).join(" ")))
  .finally(() => {
    if (server) server.kill();
    if (server2) server2.kill();
    const failed = results.filter((r) => !r.ok);
    console.log(`\n${results.length - failed.length}/${results.length} checks passed`);
    setTimeout(() => process.exit(failed.length ? 1 : 0), 300);
  });
