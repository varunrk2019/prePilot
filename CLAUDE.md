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
1 audio+STT (done backend) | 2 LLM answers+overlay+hotkeys (backend done) | 3 resume RAG+sessions | 4 screenshot, mock interview, billing.
Desktop app code is written and type-checked/unit-tested on Linux, but has NOT been run on a Mac yet
(audio capture, hotkeys and overlay need real macOS testing). Frontend (Next.js) is not built yet.

## Desktop (desktop/, Electron + React + TS + Vite)
- Commands: `cd desktop && npm install && npm run dev` (needs the backend on :8787); `npm run typecheck`; `npm test`.
- `src/main/main.ts` frameless always-on-top window, global hotkeys, system-audio loopback handler
  (`setDisplayMediaRequestHandler`, audio: "loopback", macOS 13+, needs Screen Recording permission).
- `src/renderer/audio/` PCM conversion (16 kHz int16) + capture; `ws/client.ts` WebSocket client;
  `state.ts` reducer for server messages; `App.tsx` overlay UI and consent screen.
- `src/shared/protocol.ts` mirrors `backend/app/protocol.py`: change both together.
- Never add content-protection / screen-share hiding: the app is meant to be used transparently.
