# PrepPilot

Real-time AI interview and meeting copilot: live transcription, question detection, and short
suggested answers in a floating overlay, plus a mock-interview mode.

Status: Phase 1 backend (live transcription + question detection). See `CLAUDE.md` for commands.

```
cd backend && uv venv .venv && uv pip install --python .venv/bin/python -e '.[dev]'
.venv/bin/python -m pytest
.venv/bin/uvicorn app.main:app --port 8787
```

Copy `.env.example` to `.env` and set `DEEPGRAM_API_KEY` (set `STT_PROVIDER=fake` to run offline).

Consent: tell all participants if a call is transcribed. Many employers prohibit AI help in
interviews; you are responsible for following those rules.
