#!/usr/bin/env bash
# One-command macOS setup: venv, dependencies, .env (keys typed into hidden prompts), desktop deps.
# Safe to re-run. Keys are written only to .env (git-ignored) and are never printed.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

echo "==> Backend environment"
if [ ! -d backend/.venv ]; then python3 -m venv backend/.venv; fi
backend/.venv/bin/pip install -q --upgrade pip
backend/.venv/bin/pip install -q -e 'backend[dev]'

echo "==> .env"
[ -f .env ] || cp .env.example .env
set_env() { # set_env KEY VALUE  (replace or append, no value echoed)
  local k="$1" v="$2"
  if grep -q "^${k}=" .env; then
    # value goes through the environment, not argv, so it never shows up in `ps`
    SETENV_VALUE="$v" python3 - "$k" <<'PY'
import os, re, sys
k, v = sys.argv[1], os.environ["SETENV_VALUE"]
p = ".env"
s = open(p).read()
s = re.sub(rf"^{re.escape(k)}=.*$", lambda _m: f"{k}={v}", s, flags=re.M)
open(p, "w").write(s)
PY
  else
    printf '%s=%s\n' "$k" "$v" >> .env
  fi
}
current() { grep "^$1=" .env | head -1 | cut -d= -f2- | cut -d' ' -f1; }

if grep -q '^DATABASE_URL=postgres' .env; then
  set_env DATABASE_URL "sqlite:///./preppilot.db"
  echo "    repaired DATABASE_URL (an old template pointed at Postgres)"
fi
if [ "$(current APP_SECRET)" = "replace-with-a-long-random-string" ] || [ -z "$(current APP_SECRET)" ]; then
  set_env APP_SECRET "$(openssl rand -hex 24)"
  echo "    generated APP_SECRET (paste it into the app's Token field)"
fi
if [ -z "$(current DEEPGRAM_API_KEY)" ]; then
  k=""; read -r -s -p "    Deepgram API key (hidden, Enter to skip): " k || true; echo
  if [ -n "$k" ]; then set_env DEEPGRAM_API_KEY "$k"; fi
fi
if [ -z "$(current ANTHROPIC_API_KEY)" ]; then
  k=""; read -r -s -p "    Anthropic API key (hidden, Enter to skip): " k || true; echo
  if [ -n "$k" ]; then set_env ANTHROPIC_API_KEY "$k"; fi
fi

if [ -z "$(current ANTHROPIC_API_KEY)" ] && [ -z "$(current GEMINI_API_KEY)" ]; then
  echo
  echo "    No Anthropic key. You can use Google Gemini's FREE tier instead."
  echo "    Get a key at https://aistudio.google.com/apikey"
  echo "    PRIVACY: on Google's free tier, your prompts (résumé text, interview transcripts)"
  echo "    may be used by Google to improve its products. Paid keys are not."
  k=""; read -r -s -p "    Gemini API key (hidden, Enter to skip): " k || true; echo
  if [ -n "$k" ]; then set_env GEMINI_API_KEY "$k"; fi
fi
# Pick the provider from what is configured (an explicit gemini choice with a key is kept).
if [ -n "$(current GEMINI_API_KEY)" ] && [ -z "$(current ANTHROPIC_API_KEY)" ]; then
  set_env LLM_PROVIDER gemini
  echo "    using Gemini (LLM_PROVIDER=gemini)"
elif [ -n "$(current ANTHROPIC_API_KEY)" ] && [ "$(current LLM_PROVIDER)" != "gemini" ]; then
  set_env LLM_PROVIDER anthropic
fi

echo "==> Desktop dependencies"
(cd desktop && npm install --no-audit --no-fund)
# Newer npm blocks install scripts; Electron needs its postinstall to download the app binary.
(cd desktop && (npm approve-scripts electron esbuild >/dev/null 2>&1 || true) && npm rebuild electron esbuild)
[ -x desktop/node_modules/electron/dist/Electron.app/Contents/MacOS/Electron ] \
  && echo "    Electron binary installed" \
  || echo "    WARNING: Electron binary missing. Run: cd desktop && npm approve-scripts --allow-scripts-pending"

cat <<MSG

Setup done. Next:
  1) Real-key check (speaks a question into the live pipeline):
       cd backend && .venv/bin/python scripts/real_e2e.py
  2) Start the backend:      cd backend && .venv/bin/uvicorn app.main:app --port 8787
  3) Start the overlay:      cd desktop && npm run dev   (a second Terminal tab)
     In the app: Settings -> Token = APP_SECRET from .env, then Start.
     Allow Screen Recording + Microphone when macOS asks, then quit and reopen the app.
MSG
