"""WebSocket /ws/stream: audio in -> STT -> transcript + question events out.

Protocol: binary frames are raw 16 kHz mono 16-bit PCM audio. Text frames from the client are
ignored for now. Query param `speaker` is `interviewer` (system audio) or `user` (microphone).
Only the interviewer's finished utterances are checked for questions.
"""
from __future__ import annotations

import asyncio
import logging

from fastapi import WebSocket, WebSocketDisconnect

from app.detect.question import UtteranceBuffer, detect_question
from app.lib.latency import LatencyTracer
from app.protocol import ErrorMsg, Latency, QuestionDetected, Speaker, Transcript
from app.stt.base import SttProvider

log = logging.getLogger("preppilot.stream")


async def handle_stream(ws: WebSocket, speaker: Speaker, stt: SttProvider) -> None:
    await ws.accept()
    tracer = LatencyTracer()
    buffer = UtteranceBuffer()

    try:
        await stt.start()
    except Exception as exc:  # log class only, never the message (may contain secrets)
        log.error("stt start failed: %s", type(exc).__name__)
        await ws.send_text(ErrorMsg(message="speech-to-text unavailable").model_dump_json())
        await ws.close(code=1011)
        return

    async def pump_audio() -> None:
        try:
            while True:
                chunk = await ws.receive_bytes()
                if tracer._marks.get("first_audio") is None:  # noqa: SLF001
                    tracer.mark("first_audio")
                await stt.send_audio(chunk)
        except (WebSocketDisconnect, RuntimeError):
            return

    async def pump_events() -> None:
        async for ev in stt.events():
            if ev.is_final and "first_final" not in tracer._marks:  # noqa: SLF001
                tracer.mark("first_final")
                ms = tracer.between("first_audio", "first_final")
                if ms is not None:
                    await ws.send_text(Latency(stage="first_audio_to_first_final", ms=ms).model_dump_json())
            await ws.send_text(
                Transcript(
                    speaker=speaker, text=ev.text, is_final=ev.is_final, speech_final=ev.speech_final
                ).model_dump_json()
            )
            utterance = buffer.add(ev.text, is_final=ev.is_final, speech_final=ev.speech_final)
            if utterance and speaker == "interviewer":
                found = detect_question(utterance)
                if found and found.question_type != "small_talk":
                    await ws.send_text(
                        QuestionDetected(text=found.text, question_type=found.question_type).model_dump_json()
                    )

    audio_task = asyncio.create_task(pump_audio())
    event_task = asyncio.create_task(pump_events())
    try:
        await asyncio.wait({audio_task, event_task}, return_when=asyncio.FIRST_COMPLETED)
    finally:
        for t in (audio_task, event_task):
            t.cancel()
        await stt.close()
        # Audio is never persisted (STORE_AUDIO=false); nothing to delete here.
