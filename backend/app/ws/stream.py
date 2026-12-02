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

from fastapi import WebSocket

from app.config import Settings
from app.detect.question import UtteranceBuffer, detect_question
from app.lib.latency import LatencyTracer
from app.llm.base import LlmClient
from app.llm.prompts import (
    SessionContext,
    build_system_prompt,
    build_user_prompt,
    pick_model,
)
from app.protocol import (
    AnswerDone,
    AnswerToken,
    ErrorMsg,
    Latency,
    QuestionDetected,
    QuestionType,
    Speaker,
    Transcript,
)
from app.stt.base import SttProvider

log = logging.getLogger("preppilot.stream")

_VALID_STYLES = {"concise", "star", "natural", "detailed"}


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
                 cfg: Settings) -> None:
        self.ws, self.speaker, self.stt, self.llm, self.cfg = ws, speaker, stt, llm, cfg
        self.ctx = SessionContext()
        self.tracer = LatencyTracer()
        self.buffer = UtteranceBuffer()
        self.question_id = 0
        self.answer_task: asyncio.Task[None] | None = None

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
        system = build_system_prompt(self.ctx, qtype)
        user = build_user_prompt(self.ctx, question)
        model = pick_model(qtype, self.cfg.llm_model_fast, self.cfg.llm_model_strong)
        first = True
        try:
            async for tok in self.llm.stream(
                system=system, user=user, model=model, max_tokens=self.cfg.llm_max_tokens
            ):
                if first:
                    first = False
                    tracer.mark("first_token")
                    ms = tracer.between("question", "first_token")
                    if ms is not None:
                        await self.send(Latency(stage="question_to_first_token", ms=ms))
                await self.send(AnswerToken(question_id=qid, text=tok))
            await self.send(AnswerDone(question_id=qid))
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001
            log.error("answer failed: %s", type(exc).__name__)
            await self.send(ErrorMsg(message="answer failed"))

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
            if self.speaker != "interviewer":
                continue
            found = detect_question(utterance)
            if found and found.question_type != "small_talk":
                await self.send(
                    QuestionDetected(text=found.text, question_type=found.question_type)
                )
                await self.answer(found.text, found.question_type)


async def handle_stream(
    ws: WebSocket, speaker: Speaker, stt: SttProvider, llm: LlmClient, cfg: Settings
) -> None:
    await ws.accept()
    sess = Session(ws, speaker, stt, llm, cfg)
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
        # Audio is never persisted (STORE_AUDIO=false); nothing to delete here.
