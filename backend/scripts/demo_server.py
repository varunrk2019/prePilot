"""Run the REAL backend with scripted speech and pre-written answers, for recorded demos.

Everything except the two outside services is real: question detection, topic classification,
reference-card lookup, résumé retrieval, prompts, grounding check, sessions and history. The speech
(an interviewer asking scripted questions) and the answers (written by hand, in the spoken style the
prompts ask for) are stand-ins for Deepgram and Claude, so this shows the flow, not real model output.

    cd backend && .venv/bin/python scripts/demo_server.py [--port 8787]
"""
from __future__ import annotations

import argparse
import asyncio
import os
from collections.abc import AsyncIterator

import uvicorn

import app.main as main
from app.config import Settings
from app.llm.fake import FakeLlm
from app.stt.base import SttEvent
from app.stt.fake import FakeStt

QUESTIONS = [
    "Tell me about the Kafka migration you led.",
    "What is the difference between LangChain and LangGraph?",
    "How does a HashMap work internally in Java?",
    "Design a rate limiter.",
    "Tell me about a time you reduced infrastructure costs.",
]

ANSWERS = {
    "kafka migration": (
        "Short answer: I led the move of 12 services onto Kafka at Acme, and it cut our p99 latency "
        "from 800ms to 300ms.\n"
        "• The problem: those services called each other synchronously, so one slow dependency stalled the rest.\n"
        "• What I did: I led the migration to event-driven messaging and mentored 4 engineers through it.\n"
        "• The hard part: partition rebalancing storms when consumers restarted together. We fixed it with "
        "static membership and cooperative rebalancing.\n"
        "• The result: p99 latency went from 800ms to 300ms."
    ),
    "langchain": (
        "Short answer: LangChain gives you the building blocks, and LangGraph gives you the control flow for agents.\n"
        "• LangChain is the toolbox: model wrappers, prompt templates, retrievers and tools, plus a pipe syntax to "
        "chain them in a straight line.\n"
        "• LangGraph is the orchestrator: nodes and edges around a shared state, so you can branch, loop and retry.\n"
        "• The deciding factor is the loop. A one-shot RAG pipeline is fine as a chain; an agent that calls tools "
        "until it is done needs a graph.\n"
        "• LangGraph also adds checkpointing, so you can pause for a human approval and resume, or recover after a failure.\n"
        "• They are complementary: LangGraph for the flow, LangChain components inside the nodes."
    ),
    "hashmap": (
        "Short answer: a HashMap is an array of buckets, and the key's hashCode decides which bucket an entry lands in.\n"
        "• Put: it hashes the key and picks a bucket. If the spot is taken it chains the entries, and turns long "
        "chains into a tree so lookups stay fast.\n"
        "• Get: same hash, then equals() to find the right key inside the bucket. That is why equals and hashCode "
        "must agree.\n"
        "• Resize: at 75% load it doubles the array and redistributes the entries, so pre-size it if you know the count.\n"
        "• Gotchas: mutable keys break lookups, and HashMap is not thread-safe. For concurrency use ConcurrentHashMap."
    ),
    "rate limiter": (
        "Short answer: I would use a token bucket per client, with the counters in Redis so every server shares the same limits.\n"
        "• Requirements first: a limit per user or API key, low latency, and a clear 429 with a Retry-After header.\n"
        "• Algorithm: a token bucket allows short bursts but caps the average rate. A sliding window is smoother "
        "but costs more memory.\n"
        "• Storage: one Redis key per client, updated atomically with a small Lua script so two servers cannot race.\n"
        "• Placement: at the API gateway, so abusive traffic never reaches the services.\n"
        "• Trade-offs: if Redis is down, fail open for normal traffic and fail closed on sensitive endpoints; "
        "shard the keys by client id as traffic grows."
    ),
    # Deliberately invented: shows the warning banner the grounding check raises.
    "infrastructure costs": (
        "Short answer: I cut our infrastructure bill by 40% at Globex by right-sizing the Kafka clusters.\n"
        "• I measured utilisation across 25 brokers and found most were idle.\n"
        "• I consolidated them and moved cold topics to cheaper storage.\n"
        "• The result: a 40% saving with no change in latency."
    ),
    "ai agents": (
        "Short answer: an agent is an LLM in a loop. It decides which tool to call, looks at the result, and "
        "repeats until the job is done.\n"
        "• The loop is reason, act, observe: the model picks an action, your code runs the tool, and the result "
        "goes back into the prompt.\n"
        "• Tools are just functions with a schema. The model never executes anything itself; your application does.\n"
        "• Use an agent only when the path depends on intermediate results. If the steps are fixed, a plain "
        "workflow is cheaper and more predictable.\n"
        "• Guardrails matter: step limits, cost budgets, input validation, and human approval for risky actions."
    ),
}


class DemoLlm:
    """Pre-written answers for the scripted questions; everything else uses the normal fake LLM."""

    def __init__(self) -> None:
        self._fallback = FakeLlm()
        self.last: dict = {}

    async def stream(self, *, system: str, user: str, model: str, max_tokens: int,  # type: ignore[override]
                     image_b64: str | None = None, image_media_type: str = "image/png") -> AsyncIterator[str]:
        # Scripted answers only for real answering prompts, never for summaries or mock-interview calls.
        marker = "Question to answer now:"
        question = user.rsplit(marker, 1)[-1].lower() if marker in user else ""
        for key, answer in ANSWERS.items():
            if question and key in question:
                for word in answer.split(" "):
                    yield word + " "
                    await asyncio.sleep(0.035)  # looks like streaming
                return
        async for tok in self._fallback.stream(system=system, user=user, model=model, max_tokens=max_tokens,
                                               image_b64=image_b64, image_media_type=image_media_type):
            yield tok


def build_app(db_url: str, seconds_between_questions: int = 16):
    calls = {"n": 0}

    def make_stt(_cfg: Settings) -> FakeStt:
        calls["n"] += 1
        # The app opens the interviewer connection first, then the microphone one.
        if calls["n"] % 2 == 1:
            return FakeStt([SttEvent(q, True, True) for q in QUESTIONS],
                           bytes_per_event=32000 * seconds_between_questions)
        return FakeStt()

    main.make_stt = make_stt  # type: ignore[assignment]
    main.make_llm = lambda _cfg: DemoLlm()  # type: ignore[assignment]
    cfg = Settings(_env_file=None, stt_provider="fake", llm_provider="fake",
                   app_secret="dev-secret-change-me", database_url=db_url)
    return main.create_app(cfg)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8787)
    ap.add_argument("--db", default=os.environ.get("DEMO_DB", "sqlite:////tmp/preppilot-demo.db"))
    a = ap.parse_args()
    uvicorn.run(build_app(a.db), host="127.0.0.1", port=a.port, log_level="warning")
