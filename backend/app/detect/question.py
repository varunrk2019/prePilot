"""Rule-based question detector. Fast (no network) so it never blocks the latency budget.

Phase 2 can layer an LLM classifier on top for ambiguous utterances.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from app.protocol import QuestionType

_SMALL_TALK = (
    "how are you", "how's your day", "how is your day", "can you hear me", "can you see my",
    "nice to meet", "good morning", "good afternoon", "how's it going", "hope you're doing",
    "is my audio", "can everyone hear",
)
_CODING = (
    "write a function", "write code", "implement", "algorithm", "linked list", "binary tree",
    "array", "string", "time complexity", "space complexity", "leetcode", "dynamic programming",
    "hash map", "recursion", "sort ", "reverse a", "two sum", "write a program", "code a",
)
_SYSTEM_DESIGN = (
    "design a", "design an", "system design", "architecture", "scale", "scalable",
    "load balancer", "sharding", "high availability", "microservice", "throughput",
    "how would you build", "url shortener", "rate limiter", "cache",
)
_BEHAVIORAL = (
    "tell me about a time", "describe a time", "tell me about yourself", "walk me through your",
    "your weakness", "your strength", "why do you want", "why are you leaving",
    "why are you looking", "conflict", "challenge you", "disagree", "failure", "proud of",
    "leadership", "teamwork", "difficult situation", "five years", "5 years", "why should we hire",
)
_STARTERS = (
    "what", "why", "how", "when", "where", "who", "which", "can you", "could you", "would you",
    "do you", "did you", "have you", "are you", "is there", "tell me", "walk me", "describe",
    "explain", "design", "write", "implement", "give me", "talk about", "share",
)


@dataclass(frozen=True)
class DetectedQuestion:
    text: str
    question_type: QuestionType


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def detect_question(text: str) -> DetectedQuestion | None:
    """Return the question and its type, or None if the utterance isn't a question."""
    raw = text.strip()
    t = _norm(raw)
    if len(t.split()) < 3:
        return None

    is_question = raw.endswith("?") or any(
        re.match(rf"^(?:and |so |okay |ok |now )?{re.escape(s)}\b", t) for s in _STARTERS
    )
    if not is_question:
        return None

    if any(k in t for k in _SMALL_TALK):
        qtype: QuestionType = "small_talk"
    elif any(k in t for k in _BEHAVIORAL):
        qtype = "behavioral"
    elif any(k in t for k in _SYSTEM_DESIGN):
        qtype = "system_design"
    elif any(k in t for k in _CODING):
        qtype = "coding"
    else:
        qtype = "technical"
    return DetectedQuestion(text=raw, question_type=qtype)


class UtteranceBuffer:
    """Accumulates final transcript segments until the speaker pauses (speech_final)."""

    def __init__(self) -> None:
        self._parts: list[str] = []

    def add(self, text: str, *, is_final: bool, speech_final: bool) -> str | None:
        """Feed a transcript event. Returns the full utterance once it is complete."""
        if is_final and text.strip():
            self._parts.append(text.strip())
        if speech_final and self._parts:
            utterance = " ".join(self._parts)
            self._parts.clear()
            return utterance
        return None
