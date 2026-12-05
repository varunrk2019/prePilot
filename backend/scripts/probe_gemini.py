"""Measure how fast each Gemini model starts answering, through the app's own client.

    cd backend && .venv/bin/python scripts/probe_gemini.py

Sends a realistic interview question (the real prompt) to several models and thinking levels, and
prints time to the first word and the total time. Use it to pick GEMINI_MODEL_FAST / _STRONG /
GEMINI_THINKING_LEVEL in .env. Uses a handful of requests from your free quota. Never prints keys.
"""
from __future__ import annotations

import asyncio
import time

from app.config import Settings
from app.knowledge.library import notes_for
from app.llm.errors import friendly
from app.llm.gemini_client import GeminiLlm
from app.llm.prompts import SessionContext, build_system_prompt, build_user_prompt

QUESTION = "What is the difference between LangChain and LangGraph?"
CANDIDATES = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.6-flash", "gemini-3.8-flash"]
LEVELS = ["", "low"]


async def one(cfg: Settings, model: str, level: str) -> tuple[float | None, float, int, str]:
    llm = GeminiLlm(api_key=cfg.gemini_api_key, thinking_level=level, timeout_s=30)
    ctx = SessionContext()
    ctx.notes = [f"{c.title}:\n{c.body}" for c in notes_for(QUESTION, k=2, qtype="ai")]
    ctx.add_turn("interviewer", QUESTION)
    t0 = time.perf_counter()
    first, words = None, 0
    async for tok in llm.stream(system=build_system_prompt(ctx, "ai"), user=build_user_prompt(ctx, QUESTION),
                                model=model, max_tokens=cfg.llm_max_tokens):
        if first is None:
            first = time.perf_counter() - t0
        words += len(tok.split())
    total = time.perf_counter() - t0
    return first, total, words, ("" if words else friendly(llm.last_error))


async def main() -> int:
    cfg = Settings()
    if not cfg.gemini_api_key:
        print("Set GEMINI_API_KEY in .env first (free: https://aistudio.google.com/apikey)")
        return 1
    models = list(dict.fromkeys([cfg.gemini_model_fast, cfg.gemini_model_strong, *CANDIDATES]))
    print(f"{'model':<26}{'thinking':<10}{'first word':>11}{'total':>9}{'words':>7}  note")
    best: tuple[float, str, str] | None = None
    for model in models:
        for level in LEVELS:
            try:
                first, total, words, note = await one(cfg, model, level)
            except Exception as exc:  # noqa: BLE001
                first, total, words, note = None, 0.0, 0, type(exc).__name__
            f = f"{first:.1f}s" if first is not None else "-"
            print(f"{model:<26}{level or 'default':<10}{f:>11}{total:>8.1f}s{words:>7}  {note}")
            if first is not None and words >= 40 and (best is None or first < best[0]):
                best = (first, model, level)
            await asyncio.sleep(1.5)  # be gentle with free-tier rate limits
    print()
    if best:
        print(f"Fastest usable: {best[1]} (thinking={best[2] or 'default'}) first word in {best[0]:.1f}s")
        print("Suggested .env lines:")
        print(f"  GEMINI_MODEL_FAST={best[1]}\n  GEMINI_MODEL_STRONG={best[1]}")
        if best[2]:
            print(f"  GEMINI_THINKING_LEVEL={best[2]}")
        print("(Using one fast model for both avoids slow answers; raise STRONG later if quality needs it.)")
    else:
        print("No model produced a usable answer: check the messages above (key, limits, model names).")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
