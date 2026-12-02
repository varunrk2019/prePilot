#!/usr/bin/env bash
# Run every quality gate. Exit non-zero if any gate fails.
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PY="${PYTHON:-$ROOT/backend/.venv/bin/python}"
[ -x "$PY" ] || PY="$(command -v python3)"
FAILED=0
gate() { # gate <name> <cmd...>
  local name="$1"; shift
  if (cd "$ROOT/backend" && "$@") >/tmp/preppilot-gate.log 2>&1; then echo "PASS  $name"
  else echo "FAIL  $name"; tail -n 20 /tmp/preppilot-gate.log; FAILED=1; fi
}
gate ruff "$PY" -m ruff check app tests
gate mypy "$PY" -m mypy app
gate pytest "$PY" -m pytest -q
exit $FAILED
