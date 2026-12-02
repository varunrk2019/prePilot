"""Concurrency stress against a RUNNING backend: N parallel sessions, each streaming a question
and waiting for the full answer. Verifies completion, persistence and absence of server errors.

Usage: python scripts/stress_live.py [--url ws://127.0.0.1:8787] [--token SECRET] [-n 50]
"""
from __future__ import annotations

import argparse
import asyncio
import json
import time

import httpx
import websockets


async def one(base_ws: str, token: str, sid: int) -> str | None:
    try:
        async with websockets.connect(f"{base_ws}/ws/stream?speaker=user&token={token}&session_id={sid}") as ws:
            await ws.send(json.dumps({"type": "answer_now", "text": f"Explain concept {sid} in detail"}))
            async with asyncio.timeout(30):
                async for raw in ws:
                    m = json.loads(raw)
                    if m["type"] == "error":
                        return f"server error: {m['message']}"
                    if m["type"] == "answer_done":
                        return None
        return "closed before answer_done"
    except Exception as exc:  # noqa: BLE001
        return f"{type(exc).__name__}: {exc}"


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="ws://127.0.0.1:8787")
    ap.add_argument("--token", default="dev-secret-change-me")
    ap.add_argument("-n", type=int, default=50)
    a = ap.parse_args()
    http = a.url.replace("ws://", "http://").replace("wss://", "https://")
    hdr = {"Authorization": f"Bearer {a.token}"}
    async with httpx.AsyncClient(headers=hdr, timeout=30) as c:
        ids = [(await c.post(f"{http}/sessions", json={})).json()["id"] for _ in range(a.n)]
        t0 = time.time()
        errs = await asyncio.gather(*(one(a.url, a.token, i) for i in ids))
        dt = time.time() - t0
        bad = [e for e in errs if e]
        saved = 0
        for i in ids:
            saved += len((await c.get(f"{http}/sessions/{i}")).json()["answers"])
        health = (await c.get(f"{http}/health")).status_code
    print(f"n={a.n} completed={a.n - len(bad)} failed={len(bad)} answers_saved={saved} "
          f"health={health} time={dt:.1f}s")
    for e in bad[:5]:
        print("  ", e)
    return 0 if not bad and saved == a.n and health == 200 else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
