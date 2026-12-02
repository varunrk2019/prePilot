"""WebSocket message shapes shared with the desktop client."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

Speaker = Literal["interviewer", "user"]
QuestionType = Literal["behavioral", "technical", "coding", "system_design", "small_talk"]


class Transcript(BaseModel):
    type: Literal["transcript"] = "transcript"
    speaker: Speaker
    text: str
    is_final: bool
    # True when the speaker paused long enough to end the utterance
    speech_final: bool = False


class QuestionDetected(BaseModel):
    type: Literal["question"] = "question"
    text: str
    question_type: QuestionType


class Latency(BaseModel):
    type: Literal["latency"] = "latency"
    stage: str
    ms: float


class ErrorMsg(BaseModel):
    type: Literal["error"] = "error"
    message: str
