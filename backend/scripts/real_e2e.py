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

from app.config import ConfigError, Settings
from app.llm import make_llm
from app.llm.errors import friendly
from app.stt.deepgram import DeepgramStt

PHRASE = "Tell me about a time you handled a conflict in your team."
results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> bool:
    results.append((name, ok, detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  - {detail}" if detail else ""))
    return ok


def _snippet(body: bytes | str | None) -> str:
    """The provider's own error text (never contains our key), trimmed."""
    if not body:
        return ""
    text = body.decode("utf-8", "replace") if isinstance(body, bytes) else body
    try:
        obj = json.loads(text)
        text = str(obj.get("err_msg") or obj.get("error", {}).get("message") or obj.get("message") or text)
    except (ValueError, AttributeError):
        pass
    return " ".join(text.split())[:160]


async def deepgram_handshake(cfg: Settings) -> tuple[bool, str]:
    """Open the same live connection the app opens, then close it."""
    stt = DeepgramStt(api_key=cfg.deepgram_api_key, model=cfg.deepgram_model, language=cfg.stt_language,
                      sample_rate=cfg.sample_rate, endpointing_ms=cfg.endpointing_ms)
    try:
        await asyncio.wait_for(stt.start(), timeout=20)
        await stt.close()
        return True, "live connection opened"
    except websockets.exceptions.InvalidStatus as exc:
        code = exc.response.status_code
        hint = {401: "key rejected", 403: "key lacks permission"}.get(code, "")
        return False, f"HTTP {code} {hint} {_snippet(exc.response.body)}".strip()
    except Exception as exc:  # noqa: BLE001
        return False, type(exc).__name__


async def llm_probe(llm, model: str) -> tuple[bool, str]:
    """One tiny streamed request through the app's own client: time to first word."""
    t0 = time.perf_counter()
    first = None
    text = ""
    async for tok in llm.stream(system="Reply briefly.", user="Reply with the word ok.", model=model,
                                max_tokens=64):
        if first is None:
            first = time.perf_counter() - t0
        text += tok
    if text.strip():
        return True, f"first word in {first:.1f}s"
    return False, friendly(getattr(llm, "last_error", None))


def check_keys(cfg: Settings) -> None:
    if cfg.stt_provider == "fake":
        print("SKIP  Deepgram key check (STT_PROVIDER=fake)")
    elif not cfg.deepgram_api_key:
        check("Deepgram key present", False, "set DEEPGRAM_API_KEY in .env")
    else:
        ok, detail = asyncio.run(deepgram_handshake(cfg))
        check("Deepgram live connection accepted the key", ok, detail)
    if cfg.llm_provider == "fake":
        print("SKIP  AI key check (LLM_PROVIDER=fake)")
        return
    try:
        llm = make_llm(cfg)
    except ConfigError as exc:
        check("AI provider configured", False, str(exc))
        return
    for label, model in (("fast", cfg.fast_model), ("strong", cfg.strong_model)):
        ok, detail = asyncio.run(llm_probe(llm, model))
        check(f"{cfg.llm_provider} {label} model ({model}) answers", ok, detail)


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
