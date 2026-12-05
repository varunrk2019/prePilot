# PrepPilot

Real-time AI interview and meeting copilot: live transcription, question detection, and short
suggested answers in a floating overlay, plus a mock-interview mode.

Status: backend (STT stream, answers, sessions, resume retrieval, mock interview, screenshot answers) and
Electron overlay are built. See `CLAUDE.md` for architecture, commands and what is not verified yet.

```
cd backend && uv venv .venv && uv pip install --python .venv/bin/python -e '.[dev]'
.venv/bin/python -m pytest
.venv/bin/uvicorn app.main:app --port 8787
```

macOS quick start (installs everything, asks for your keys in hidden prompts):

```
bash scripts/setup_mac.sh
cd backend && .venv/bin/python scripts/real_e2e.py   # speaks a question into the real pipeline
```

Desktop overlay (needs the backend running):

```
cd desktop && npm install && npm run dev
```

On macOS, grant Screen Recording (system audio) and Microphone permission to your terminal/Electron
when asked, then restart. Set `STT_PROVIDER=fake` / `LLM_PROVIDER=fake` in `.env` to try without keys.

Claude subscription option: `LLM_PROVIDER=claude_cli` (needs Claude Code installed and logged in; no API key).
Compare models: `cd backend && .venv/bin/python scripts/compare_models.py`.

Free LLM option: set `LLM_PROVIDER=gemini` and `GEMINI_API_KEY` (aistudio.google.com/apikey). On the free
tier Google may use your prompts, including résumé text and transcripts, to improve its products.

Copy `.env.example` to `.env` and set `DEEPGRAM_API_KEY` (set `STT_PROVIDER=fake` to run offline).

Consent: tell all participants if a call is transcribed. Many employers prohibit AI help in
interviews; you are responsible for following those rules.
