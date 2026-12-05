"""Real-key end-to-end check: speak a question into the live pipeline and verify every stage.

    cd backend && .venv/bin/python scripts/real_e2e.py            # macOS: uses the `say` voice
    .venv/bin/python scripts/real_e2e.py --wav question.wav       # any 16 kHz mono 16-bit WAV

Steps: (1) validate the Deepgram and Anthropic keys with tiny real calls, (2) start the backend,
(3) stream the spoken question over /ws/stream as the interviewer, (4) check the transcript, the
detected question, the streamed answer and the latency budget. Keys are never printed.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import platform
import shutil
import subprocess
import sys
import tempfile
import time
import wave
from pathlib import Path

import httpx
import websockets

from app.config import Settings

PHRASE = "Tell me about a time you handled a conflict in your team."
results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> bool:
    results.append((name, ok, detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  - {detail}" if detail else ""))
    return ok


def check_keys(cfg: Settings) -> None:
    if cfg.stt_provider == "fake":
        print("SKIP  Deepgram key check (STT_PROVIDER=fake)")
    else:
        if not cfg.deepgram_api_key:
            check("Deepgram key present", False, "set DEEPGRAM_API_KEY in .env")
        else:
            try:
                r = httpx.get("https://api.deepgram.com/v1/projects", timeout=15,
                              headers={"Authorization": f"Token {cfg.deepgram_api_key}"})
                check("Deepgram key accepted", r.status_code == 200, f"HTTP {r.status_code}")
            except httpx.HTTPError as exc:
                check("Deepgram reachable", False, type(exc).__name__)
    if cfg.llm_provider == "fake":
        print("SKIP  Anthropic key check (LLM_PROVIDER=fake)")
        return
    if cfg.llm_provider == "gemini":
        if not cfg.gemini_api_key:
            check("Gemini key present", False, "set GEMINI_API_KEY in .env (free: aistudio.google.com/apikey)")
            return
        for label, model in (("fast", cfg.fast_model), ("strong", cfg.strong_model)):
            try:
                r = httpx.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                    headers={"x-goog-api-key": cfg.gemini_api_key}, timeout=45,
                    json={"contents": [{"role": "user", "parts": [{"text": "Reply with the word ok."}]}],
                          "generationConfig": {"maxOutputTokens": 8}},
                )
                hint = {401: "key rejected", 403: "key rejected", 404: "model id not found: fix GEMINI_MODEL_* in .env",
                        429: "rate limited (free tier)"}.get(r.status_code, "")
                check(f"Gemini {label} model ({model}) works", r.status_code == 200,
                      f"HTTP {r.status_code} {hint}".strip())
            except httpx.HTTPError as exc:
                check(f"Gemini {label} model reachable", False, type(exc).__name__)
        return
    if not cfg.anthropic_api_key:
        check("Anthropic key present", False, "set ANTHROPIC_API_KEY in .env")
        return
    for label, model in (("fast", cfg.fast_model), ("strong", cfg.strong_model)):
        try:
            r = httpx.post(
                "https://api.anthropic.com/v1/messages", timeout=30,
                headers={"x-api-key": cfg.anthropic_api_key, "anthropic-version": "2023-06-01"},
                json={"model": model, "max_tokens": 8,
                      "messages": [{"role": "user", "content": "Reply with the word ok."}]},
            )
            hint = {401: "key rejected", 404: "model id not found: fix LLM_MODEL_* in .env",
                    429: "rate limited or no credit"}.get(r.status_code, "")
            check(f"Anthropic {label} model ({model}) works", r.status_code == 200,
                  f"HTTP {r.status_code} {hint}".strip())
        except httpx.HTTPError as exc:
            check(f"Anthropic {label} model reachable", False, type(exc).__name__)


def make_wav(path: Path) -> bool:
    if platform.system() != "Darwin" or not shutil.which("say"):
        return False
    proc = subprocess.run(["say", "-o", str(path), "--data-format=LEI16@16000", PHRASE],
                          capture_output=True)
    return proc.returncode == 0 and path.exists()


def read_pcm(path: Path, min_seconds: float) -> bytes:
    with wave.open(str(path), "rb") as w:
        if (w.getnchannels(), w.getsampwidth(), w.getframerate()) != (1, 2, 16000):
            raise SystemExit("WAV must be 16 kHz, mono, 16-bit. Convert: "
                             "afconvert -f WAVE -d LEI16@16000 -c 1 in.aiff out.wav")
        pcm = w.readframes(w.getnframes())
    need = int(16000 * 2 * min_seconds)
    return pcm + b"\x00" * max(0, need - len(pcm))


async def run_stream(url: str, token: str, pcm: bytes, expect: str, wait_s: float) -> None:
    msgs: list[dict] = []
    async with websockets.connect(f"{url}/ws/stream?speaker=interviewer&token={token}") as ws:
        async def reader() -> None:
            async for raw in ws:
                msgs.append(json.loads(raw))

        task = asyncio.create_task(reader())
        chunk = 3200  # 100 ms of 16 kHz 16-bit mono
        for i in range(0, len(pcm), chunk):
            await ws.send(pcm[i:i + chunk])
            await asyncio.sleep(0.1)  # real-time pacing
        for _ in range(int(wait_s * 10)):  # silence lets the STT end the utterance
            await ws.send(b"\x00" * chunk)
            await asyncio.sleep(0.1)
            if any(m["type"] == "answer_done" for m in msgs):
                break
        task.cancel()

    finals = " ".join(m["text"] for m in msgs if m["type"] == "transcript" and m["is_final"])
    check("transcript received from real speech-to-text", bool(finals), finals[:80])
    check(f"transcript contains '{expect}'", expect.lower() in finals.lower())
    q = next((m for m in msgs if m["type"] == "question"), None)
    check("question detected", q is not None, q["question_type"] if q else "")
    answer = "".join(m["text"] for m in msgs if m["type"] == "answer_token")
    check("answer streamed from the LLM", len(answer) > 20, answer[:90].replace("\n", " "))
    check("answer finished", any(m["type"] == "answer_done" for m in msgs))
    errs = [m["message"] for m in msgs if m["type"] == "error"]
    check("no error messages from the server", not errs, "; ".join(errs))
    lat = {m["stage"]: m["ms"] for m in msgs if m["type"] == "latency"}
    for stage, ms in lat.items():
        print(f"      latency {stage}: {ms:.0f} ms")
    ttft = lat.get("question_to_first_token")
    if ttft is not None:
        check("question -> first token under 2000 ms", ttft < 2000, f"{ttft:.0f} ms")


def wait_health(url: str, timeout: float = 25.0) -> bool:
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            if httpx.get(url + "/health", timeout=2).status_code == 200:
                return True
        except httpx.HTTPError:
            time.sleep(0.4)
    return False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--wav")
    ap.add_argument("--port", type=int, default=8787)
    ap.add_argument("--expect", default="conflict")
    ap.add_argument("--min-seconds", type=float, default=0.0, help="pad audio to this length")
    ap.add_argument("--wait", type=float, default=12.0)
    args = ap.parse_args()

    cfg = Settings()
    print(f"providers: stt={cfg.stt_provider} llm={cfg.llm_provider}")
    check_keys(cfg)
    if any(not ok for _, ok, _ in results):
        print("\nFix the failing key checks first (edit .env), then re-run.")
        return 1

    wav = Path(args.wav) if args.wav else Path(tempfile.mkdtemp()) / "question.wav"
    if not args.wav and not make_wav(wav):
        print("No macOS `say` available: pass --wav question.wav (16 kHz mono 16-bit).")
        return 1
    pcm = read_pcm(wav, args.min_seconds)

    url = f"http://127.0.0.1:{args.port}"
    server = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(args.port)],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        if not check("backend started", wait_health(url)):
            return 1
        asyncio.run(run_stream(f"ws://127.0.0.1:{args.port}", cfg.app_secret, pcm,
                               args.expect, args.wait))
    finally:
        server.terminate()
        server.wait(timeout=10)

    failed = [r for r in results if not r[1]]
    print(f"\n{len(results) - len(failed)}/{len(results)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
