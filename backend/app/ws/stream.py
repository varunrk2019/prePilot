"""WebSocket /ws/stream: audio in -> STT -> transcript, question and streamed answer events out.

Client -> server:
  * binary frames: raw 16 kHz mono 16-bit PCM audio
  * text frame `{"type":"context","resume":...,"job_description":...,"role":...,"company":...,
    "style":"concise|star|natural|detailed","language":"Python"}`: per-session personalisation
  * text frame `{"type":"answer_now","text":"..."}`: manual question (hotkey / chat box)
Query param `speaker` is `interviewer` (system audio) or `user` (microphone). Only the
interviewer's finished utterances are checked for questions.
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from collections.abc import Callable
from typing import Any

from fastapi import WebSocket

from app.billing.service import record_usage, start_session
from app.config import Settings
from app.db.models import AnswerRow, SessionRow, TranscriptTurn
from app.db.session import Database
from app.detect.question import UtteranceBuffer, detect_question
from app.knowledge.library import notes_for
from app.lib.latency import LatencyTracer
from app.llm.base import LlmClient
from app.llm.grounding import unsupported_claims
from app.llm.prompts import (
    SessionContext,
    build_system_prompt,
    build_user_prompt,
    pick_model,
)
from app.llm.util import failure_text
from app.protocol import (
    AnswerDone,
    AnswerToken,
    AnswerWarning,
    ErrorMsg,
    Latency,
    QuestionDetected,
    QuestionType,
    Speaker,
    Transcript,
)
from app.rag.service import retrieve_context
from app.stt.base import SttProvider

log = logging.getLogger("preppilot.stream")

# Failures where trying the fast model can help (a bad key would fail the same way, so not "auth").
_RETRYABLE = {"network", "timeout", "server", "rate_limit", "not_found", "empty"}
_VALID_STYLES = {"spoken", "concise", "star", "natural", "detailed"}
# Questions aimed at the candidate's own experience: answers to these are checked against the résumé.
_ABOUT_YOU = re.compile(
    r"\b(your|you've|you have|you (?:built|used|worked|implemented|did|designed|led|handled|managed|"
    r"developed|wrote|deployed|chose|decided|picked|tested|migrated|owned))\b", re.IGNORECASE)


def apply_context_frame(ctx: SessionContext, frame: dict) -> None:
    """Copy whitelisted string fields from a client `context` frame into the session."""
    for key in ("resume", "job_description", "role", "company", "language"):
        val = frame.get(key)
        if isinstance(val, str):
            setattr(ctx, key, val[:20000])
    if frame.get("style") in _VALID_STYLES:
        ctx.style = frame["style"]


class Session:
    def __init__(self, ws: WebSocket, speaker: Speaker, stt: SttProvider, llm: LlmClient,
                 cfg: Settings, db: Database | None = None, session_id: int | None = None) -> None:
        self.ws, self.speaker, self.stt, self.llm, self.cfg = ws, speaker, stt, llm, cfg
        self.db, self.session_id = db, session_id
        self.ctx = SessionContext()
        self.tracer = LatencyTracer()
        self.buffer = UtteranceBuffer()
        self.question_id = 0
        self.answer_task: asyncio.Task[None] | None = None

    def persist(self, fn: Callable[[Any], None]) -> None:
        """Run a DB write for this session; never let a storage error break the live stream."""
        if self.db is None or self.session_id is None:
            return
        try:
            with self.db.session() as db:
                fn(db)
        except Exception as exc:  # noqa: BLE001
            log.error("persist failed: %s", type(exc).__name__)

    def record_turn(self, speaker: str, text: str) -> None:
        sid = self.session_id
        self.persist(lambda d: d.add(TranscriptTurn(session_id=sid, speaker=speaker, text=text)))

    def knowledge_notes(self, question: str, qtype: str) -> list[str]:
        """Curated reference cards for technical questions (none for behavioral or small talk)."""
        if qtype in ("behavioral", "small_talk"):
            return []
        try:
            return [f"{c.title}:\n{c.body}" for c in notes_for(question, k=2, qtype=qtype)]
        except Exception as exc:  # noqa: BLE001 - notes are a bonus; never break the answer
            log.error("knowledge lookup failed: %s", type(exc).__name__)
            return []

    def retrieve(self, question: str) -> list[str]:
        if self.db is None:
            return []
        try:
            with self.db.session() as db:
                return retrieve_context(db, self.session_id, question)
        except Exception as exc:  # noqa: BLE001
            log.error("retrieval failed: %s", type(exc).__name__)
            return []

    async def send(self, model) -> None:  # noqa: ANN001 - any pydantic message
        await self.ws.send_text(model.model_dump_json())

    async def answer(self, question: str, qtype: QuestionType) -> None:
        """Stream an answer; a newer question cancels the previous one."""
        if self.answer_task and not self.answer_task.done():
            self.answer_task.cancel()
        self.question_id += 1
        qid = self.question_id
        self.answer_task = asyncio.create_task(self._run_answer(qid, question, qtype))

    async def _run_answer(self, qid: int, question: str, qtype: QuestionType) -> None:
        tracer = LatencyTracer()
        tracer.mark("question")
        self.ctx.retrieved = self.retrieve(question)
        self.ctx.notes = self.knowledge_notes(question, qtype)
        system = build_system_prompt(self.ctx, qtype)
        user = build_user_prompt(self.ctx, question)
        model = pick_model(qtype, self.cfg.fast_model, self.cfg.strong_model)
        # A slow or failing strong model must not leave the user with nothing: retry once with the
        # fast model (not for auth errors, which the fast model would hit too).
        attempts = [model] if model == self.cfg.fast_model else [model, self.cfg.fast_model]
        first = True
        collected: list[str] = []
        try:
            for attempt in attempts:
                async for tok in self.llm.stream(
                    system=system, user=user, model=attempt, max_tokens=self.cfg.llm_max_tokens
                ):
                    if first:
                        first = False
                        tracer.mark("first_token")
                        ms = tracer.between("question", "first_token")
                        if ms is not None:
                            await self.send(Latency(stage="question_to_first_token", ms=ms))
                    collected.append(tok)
                    await self.send(AnswerToken(question_id=qid, text=tok))
                if collected or getattr(self.llm, "last_error", None) not in _RETRYABLE:
                    break
                log.error("model %s gave no answer (%s); trying the fast model", attempt,
                          getattr(self.llm, "last_error", None))
            if not collected:
                # Nothing came back: tell the user why instead of showing a blank answer.
                await self.send(ErrorMsg(message=failure_text(self.llm)))
            await self.send(AnswerDone(question_id=qid))
            full = "".join(collected)
            if full and (qtype == "behavioral" or _ABOUT_YOU.search(question)):
                await self.warn_if_unsupported(qid, question, full)
            if full:
                sid = self.session_id
                self.persist(lambda d: d.add(
                    AnswerRow(session_id=sid, question=question, qtype=qtype, text=full)))
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001
            log.error("answer failed: %s", type(exc).__name__)
            await self.send(ErrorMsg(message="answer failed"))

    async def warn_if_unsupported(self, qid: int, question: str, answer: str) -> None:
        """Flag invented numbers/names in a first-person experience answer."""
        sources = [*self.ctx.retrieved, self.ctx.resume, self.ctx.job_description]
        sources = [s for s in sources if s.strip()]
        if not sources:
            await self.send(AnswerWarning(
                question_id=qid, claims=[],
                note="No résumé loaded: this example is made up. Use a real one of your own."))
            return
        claims = unsupported_claims(answer, sources, question)
        if claims:
            await self.send(AnswerWarning(
                question_id=qid, claims=claims[:8],
                note="Not found in your résumé or job description. Check before saying."))

    async def pump_audio(self) -> None:
        while True:
            msg = await self.ws.receive()
            if msg["type"] == "websocket.disconnect":
                return
            if msg.get("bytes") is not None:
                if "first_audio" not in self.tracer._marks:  # noqa: SLF001
                    self.tracer.mark("first_audio")
                await self.stt.send_audio(msg["bytes"])
            elif msg.get("text"):
                try:
                    frame = json.loads(msg["text"])
                except json.JSONDecodeError:
                    continue
                if not isinstance(frame, dict):
                    continue
                if frame.get("type") == "context":
                    apply_context_frame(self.ctx, frame)
                elif frame.get("type") == "answer_now" and isinstance(frame.get("text"), str):
                    text = frame["text"].strip()[:2000]
                    if text:
                        found = detect_question(text)
                        await self.answer(text, found.question_type if found else "technical")

    async def pump_events(self) -> None:
        async for ev in self.stt.events():
            if ev.is_final and "first_final" not in self.tracer._marks:  # noqa: SLF001
                self.tracer.mark("first_final")
                ms = self.tracer.between("first_audio", "first_final")
                if ms is not None:
                    await self.send(Latency(stage="first_audio_to_first_final", ms=ms))
            await self.send(
                Transcript(
                    speaker=self.speaker, text=ev.text, is_final=ev.is_final,
                    speech_final=ev.speech_final,
                )
            )
            utterance = self.buffer.add(
                ev.text, is_final=ev.is_final, speech_final=ev.speech_final
            )
            if not utterance:
                continue
            self.ctx.add_turn(self.speaker, utterance)
            self.record_turn(self.speaker, utterance)
            if self.speaker != "interviewer":
                continue
            found = detect_question(utterance)
            if found and found.question_type != "small_talk":
                await self.send(
                    QuestionDetected(text=found.text, question_type=found.question_type)
                )
                await self.answer(found.text, found.question_type)


async def handle_stream(
    ws: WebSocket, speaker: Speaker, stt: SttProvider, llm: LlmClient, cfg: Settings,
    db: Database | None = None, session_id: int | None = None,
) -> None:
    await ws.accept()
    sess = Session(ws, speaker, stt, llm, cfg, db, session_id)

    if db is not None and session_id is not None:
        with db.session() as d:
            row = d.get(SessionRow, session_id)
            if row is None:
                await sess.send(ErrorMsg(message="unknown session"))
                await ws.close(code=1008)
                return
            sess.ctx.role, sess.ctx.company = row.role, row.company
            sess.ctx.job_description = row.job_description
            if speaker == "interviewer":
                ok, reason = start_session(d, cfg, session_id)
                if not ok:
                    await sess.send(ErrorMsg(message=reason))
                    await ws.close(code=1008)
                    return

    started = time.monotonic()
    try:
        await stt.start()
    except Exception as exc:  # log class only: messages may contain secrets
        log.error("stt start failed: %s", type(exc).__name__)
        await sess.send(ErrorMsg(message="speech-to-text unavailable"))
        await ws.close(code=1011)
        return

    tasks = [asyncio.create_task(sess.pump_audio()), asyncio.create_task(sess.pump_events())]
    try:
        await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    finally:
        if sess.answer_task:
            tasks.append(sess.answer_task)
        for t in tasks:
            t.cancel()
        await stt.close()
        if speaker == "interviewer" and db is not None and session_id is not None:
            secs = int(time.monotonic() - started)
            try:
                with db.session() as d:
                    record_usage(d, session_id, secs)
            except Exception as exc:  # noqa: BLE001
                log.error("usage record failed: %s", type(exc).__name__)
        # Audio is never persisted (STORE_AUDIO=false); nothing to delete here.
