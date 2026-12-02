"""Measure question -> first answer token latency against a RUNNING backend.

Usage:  python scripts/benchmark_latency.py [--url ws://localhost:8787] [--token SECRET] [-n 10]
Uses the manual `answer_now` path, so it measures prompt build + LLM time-to-first-token (the
budget is < 2000 ms). With LLM_PROVIDER=fake it only measures server overhead.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import statistics

import websockets

QUESTIONS = [
    "Tell me about a time you resolved a conflict.",
    "Explain how a hash map works.",
    "What is the difference between a process and a thread?",
]


async def one(url: str, token: str, question: str) -> float | None:
    async with websockets.connect(f"{url}/ws/stream?speaker=user&token={token}") as ws:
        await ws.send(json.dumps({"type": "answer_now", "text": question}))
        async for raw in ws:
            msg = json.loads(raw)
            if msg["type"] == "latency" and msg["stage"] == "question_to_first_token":
                return float(msg["ms"])
            if msg["type"] in ("error", "answer_done"):
                return None
    return None


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="ws://localhost:8787")
    ap.add_argument("--token", default="dev-secret-change-me")
    ap.add_argument("-n", type=int, default=10)
    args = ap.parse_args()
    samples: list[float] = []
    for i in range(args.n):
        ms = await one(args.url, args.token, QUESTIONS[i % len(QUESTIONS)])
        if ms is not None:
            samples.append(ms)
    if not samples:
        print("no samples: is the backend running and is the token right?")
        return 1
    samples.sort()
    p95 = samples[min(len(samples) - 1, int(len(samples) * 0.95))]
    print(f"n={len(samples)} p50={statistics.median(samples):.0f} ms p95={p95:.0f} ms (budget 2000 ms)")
    return 0 if p95 < 2000 else 2


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
