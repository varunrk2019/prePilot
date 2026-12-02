"""Starts a real uvicorn server and runs the live stress script against it."""
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx

BACKEND = Path(__file__).resolve().parent.parent


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def test_many_parallel_sessions_on_a_real_server(tmp_path):
    port = _free_port()
    env = {**os.environ, "STT_PROVIDER": "fake", "LLM_PROVIDER": "fake", "APP_SECRET": "s3cret",
           "DATABASE_URL": f"sqlite:///{tmp_path / 'live.db'}"}
    server = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(port)],
        cwd=BACKEND, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
    )
    try:
        for _ in range(100):
            try:
                if httpx.get(f"http://127.0.0.1:{port}/health", timeout=1).status_code == 200:
                    break
            except httpx.HTTPError:
                time.sleep(0.2)
        else:
            raise AssertionError("server did not start")
        run = subprocess.run(
            [sys.executable, "scripts/stress_live.py", "--url", f"ws://127.0.0.1:{port}",
             "--token", "s3cret", "-n", "100"],
            cwd=BACKEND, capture_output=True, text=True, timeout=120,
        )
        assert run.returncode == 0, run.stdout + run.stderr
        assert "completed=100 failed=0 answers_saved=100" in run.stdout
    finally:
        server.terminate()
        _, raw_err = server.communicate(timeout=15)  # also closes the pipe
        err = raw_err.decode() if raw_err else ""
    assert "Traceback" not in err and "locked" not in err.lower(), err[-1500:]
