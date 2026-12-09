# CLAUDE.md

## What this project is
PrepPilot: a real-time AI interview/meeting copilot. Audio in -> live transcript -> question
detection -> streamed short answers in an overlay. Mock-interview mode for practice.

## Commands
- Install: `cd backend && uv venv .venv && uv pip install --python .venv/bin/python -e '.[dev]'`
- Run API: `cd backend && .venv/bin/uvicorn app.main:app --port 8787`
- All gates (ruff, mypy, pytest): `bash scripts/check.sh`
- Single test: `cd backend && .venv/bin/python -m pytest tests/test_prompts.py -k name`

## Architecture (backend/app)
- `main.py` FastAPI app; `config.py` Settings (env/.env); `protocol.py` WebSocket message models.
- `ws/stream.py` /ws/stream: binary PCM in; transcript/question/answer_token/latency out.
  Text frames: `context` (resume, JD, style, language) and `answer_now` (manual question).
- `stt/` provider interface + Deepgram streaming + fake. `llm/` provider interface + Anthropic SSE + fake,
  `prompts.py` prompt assembly and model routing (strong model for coding/system design).
- `detect/question.py` rule-based question detector + utterance buffer (waits for speech_final).
- `lib/latency.py` per-stage latency tracer (budget: question -> first token < 2s).

## Key invariants
- API keys are server-side only. Never log secrets or provider exception messages (class names only).
- Transcript/resume/JD text is untrusted data, wrapped in tags; never treated as instructions.
- Audio is never stored (STORE_AUDIO=false). Only interviewer speech triggers answers.
- LLM clients never raise on provider errors; they end the stream.
- Answers: first person, <120 words unless code, no invented facts.
- Ruff rules E,F,I,B,W; no new `noqa`/`type: ignore` beyond existing Protocol overrides.

## Phases
1 audio+STT, 2 LLM answers+overlay+hotkeys, 3 resume RAG + sessions, 4 screenshot, mock interview, billing
meter: all built and tested on Linux (see Testing). NOT yet verified: real Deepgram/Anthropic calls,
macOS system-audio capture, packaged Electron app, Stripe (not wired), Next.js web dashboard (not built).

## Backend additions
- `db/` SQLAlchemy (SQLite default via DATABASE_URL): sessions, documents, chunks, transcript turns,
  answers, credit ledger. `rag/` parse (txt/md/pdf/docx) -> chunk -> BM25 retrieval (no embeddings yet).
- `api/` REST (bearer APP_SECRET): sessions CRUD + summary, documents, `/mock/question|score`,
  `/vision/answer`, `/billing/status|grant`. WebSocket takes `?token=&session_id=&speaker=`.
- `billing/service.py`: first FREE_SESSIONS free, then per-second credits. `/billing/grant` only with
  DEV_CREDIT_GRANTS=true. There is no payment provider yet.
- CORS allows only localhost origins and `null` (Electron file://).
- LLM providers: `anthropic`, `gemini` (free tier; `llm/gemini_client.py`), `claude_cli` (Claude subscription via
  `claude -p`; `llm/claude_cli_client.py`: never use `--bare`, it ignores the subscription login; prompt via stdin and
  system prompt via a 0600 temp file, never argv; API key env stripped; text only), `fake`. Model names come from
  `Settings.fast_model` / `strong_model` (provider-aware); never read `llm_model_*` directly. Provider
  clients never raise: they set `last_error` (auth/rate_limit/not_found/...) and the stream/REST layers show
  `llm/errors.py` text to the user. Gemini free tier lets Google use prompts to improve products: keep the
  privacy warning in `.env.example` and `setup_mac.sh`. Gemini model IDs were read from Google's pricing page
  (Dec 2026) and have NOT been called with a real key.
- Fake providers (`STT_PROVIDER=fake`, `LLM_PROVIDER=fake`) give a full offline demo.

## Interview voice, knowledge and résumé depth
- Question types: behavioral, technical, coding, system_design, lld, ai, java, database, small_talk
  (`detect/question.py`). `llm/prompts.py` has per-type guidance, the default `spoken` style (direct answer
  first, then short '• ' lines, plain text), and routes ai/coding/system_design/lld to the strong model.
- `knowledge/`: 47 curated reference cards (AI/LLM/agents/LangChain/LangGraph/MCP/RAG/evals, Java, databases,
  algorithms, HLD, LLD). `knowledge/library.py` retrieves the top 2 per question (ASR spellings like
  "lang graph", "no sequel", "n plus one" are canonicalised; a card must hit a curated title/keyword to match).
  The model is told to paraphrase notes in its own words. Cards are conceptual on purpose: framework APIs go
  stale, so keep version-specific detail out. Add a card = add to `cards_*.py` + a case in `tests/test_knowledge.py`.
- Résumé depth: `POST /resume/deep-dive` predicts follow-ups per point and lists the details the résumé lacks;
  the candidate answers in the desktop 'Résumé prep' tab, saved via `POST /documents/text` (kind `facts`) and
  retrieved into live answers. The tool only knows the résumé plus what the candidate tells it.

## Phone app (backend/app/static/m, served at /m/)
- Dependency-free PWA (vanilla ES modules, no build step) for Android Chrome: Study cards, voice Practice, Résumé
  prep, History, Settings. Served by the backend itself (same origin, strict CSP in `main.py`), installable
  (manifest + `sw.js`; bump `CACHE` in sw.js when files change). Setup: `docs/PHONE.md`, `scripts/phone_help.sh`.
- Practice has timed rounds (5/10), follow-ups (`POST /mock/followup`), a round report, and hands-free *voice mode*
  (`vad.js` end-of-speech detector + `speakThen`; it only listens to the USER's answer after the phone has spoken).
- Backend pieces: `study/bank.py` (question bank), `answering.py` (one-shot answers: résumé retrieval + reference
  notes + interview voice + fast-model fallback + invented-claims check), `api/routes_study.py`.
- DELIBERATELY ABSENT: any live-interview listening mode on the phone. The phone app is for study and practice
  (it listens to the USER's own answer). Do not add features that listen to an interviewer or hide the tool.
- All model/user text is rendered with `textContent` only: never use innerHTML/eval (a test enforces it).
- Mic needs a secure page (localhost via `adb reverse`, https tunnel, or the Chrome insecure-origin flag).
- Cloud hosting: `docs/CLOUD.md`. `PUBLIC_SERVER=true` makes startup fail on a weak `APP_SECRET` (`Settings.check_public_secret`).

## Answer correctness (what is and is not guaranteed)
- No test can prove an LLM answer is factually right. What is enforced:
  - `detect/question.py` normalises ASR text (fillers, indirect openers), matches whole words, handles
    multi-sentence turns. Accuracy corpus in `tests/data/corpus.py` (+ ASR-style variants).
  - `llm/grounding.py` flags numbers/names in behavioral answers and in 'your experience' questions that are not in the resume/JD ->
    `answer_warning` message -> amber banner in the overlay. Misses names at sentence start.
  - `llm/prompts.py` `fence()` stops untrusted text (resume, JD, transcript, mock Q/A) from closing its
    own data tag. Every prompt that embeds untrusted text must use it.
  - `app/evalkit.py` + `scripts/eval_answers.py`: measures real answers (required terms, invented claims,
    length, code + complexity, injection resistance; `--judge` adds a model second opinion).

## Testing
- Backend: `bash scripts/check.sh` (ruff, mypy, pytest). ~800 tests incl. seeded fuzz/stress and a
  live-server concurrency test (`scripts/stress_live.py`).
- Real answer quality (needs keys): `cd backend && .venv/bin/python scripts/eval_answers.py --repeats 3 --judge`.
- Desktop: `cd desktop && npm run typecheck && npm test`.
- Phone app: `node --test e2e/mobile-unit.test.mjs` (logic) and `node e2e/mobile.cjs mobile-output` (42 checks in an
  S24-sized Chromium against the real server with a fake mic; needs Playwright Chromium + backend venv).
- End to end (real server + built UI in headless Chromium, fake mic): `cd desktop && npm run build`
  then `node e2e/e2e.cjs` from the repo root (needs Playwright Chromium and the backend venv).
- Real keys on a Mac: `bash scripts/setup_mac.sh`, then `cd backend && .venv/bin/python scripts/real_e2e.py`
  (validates both keys, speaks a question with `say`, checks transcript/question/answer/latency).
- Recorded demo (real server + UI, scripted speech/answers): `cd desktop && npm run build`, then `node e2e/demo.cjs demo-output`
  (video + screenshots; `backend/scripts/demo_server.py` holds the scripted questions and answers).
- Model comparison (needs keys/CLI): `cd backend && .venv/bin/python scripts/compare_models.py --judge claude_cli:sonnet`
  writes compare-output/report.md (ranking, recommendation, every answer side by side). claude_cli models spend
  subscription allowance. `scripts/probe_gemini.py` times Gemini models.
- Latency: `python backend/scripts/benchmark_latency.py -n 10` against a running backend.
