"""Rule-based question detector. Fast (no network) so it never blocks the latency budget.

Speech-to-text output is messy: no punctuation, filler words ("okay so ..."), indirect phrasing
("I was wondering if you could ..."). The text is normalised first, then matched.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from app.protocol import QuestionType

# Leading words that carry no meaning for detection ("okay so, tell me about ...").
_FILLERS = {
    "um", "uh", "er", "erm", "ah", "hmm", "mm", "okay", "ok", "so", "well", "alright", "right",
    "now", "and", "but", "also", "great", "good", "sure", "yeah", "yes", "thanks", "thank", "you",
    "perfect", "cool", "nice", "awesome", "then", "next", "anyway", "actually", "basically",
}
# Indirect openers that wrap a real question: "I'd like you to describe ...".
_WRAPPERS = re.compile(
    r"^(?:i(?:'d| would| want| need) (?:like )?(?:you )?to|i was wondering (?:if|whether) you "
    r"(?:could|can|would)|i wanted to ask (?:you )?|can i ask (?:you )?|may i ask (?:you )?|"
    r"let's (?:talk|go over|discuss|move on to)|let us (?:talk|discuss)|next question)\s+(.*)$"
)
_STARTERS = (
    "what", "why", "how", "when", "where", "who", "which", "can you", "could you", "would you",
    "do you", "did you", "have you", "are you", "is there", "will you", "should", "tell me",
    "walk me", "describe", "explain", "design", "write", "implement*", "give me", "talk about",
    "talk me", "share", "difference between", "reverse", "find", "sort", "code", "build",
    "create", "show me", "compare", "list", "name", "define", "solve", "optimi*",
)

_SMALL_TALK = (
    "how are you", "how's your day", "how is your day", "can you hear me", "can you see my",
    "can you see the screen", "how's it going", "how is it going", "hope you're doing",
    "is my audio", "can everyone hear", "hear me okay", "how have you been", "how was your",
)
_BEHAVIORAL = (
    "tell me about a time", "tell me about yourself", "describe a time", "describe a situation",
    "walk me through your resume", "walk me through your background", "your weakness",
    "biggest weakness", "your strength", "greatest strength", "why do you want", "why are you leaving",
    "why are you looking", "why should we hire", "why this company", "conflict*", "challenge*",
    "disagree*", "failure", "failed", "proud of", "leadership", "teamwork", "difficult situation",
    "five years", "5 years", "example of", "see yourself", "work here", "tight deadline",
    "difficult coworker", "mistake*", "motivat*", "work under pressure", "greatest achievement",
)
_CODING = (
    "write a function", "write a program", "write code", "write a method", "write a script",
    "implement*", "algorithm*", "linked list", "binary tree", "binary search", "array", "string",
    "time complexity", "space complexity", "leetcode", "dynamic programming", "hash map",
    "hashmap", "recursion", "sort", "reverse", "palindrome", "two sum", "code a", "stack",
    "queue", "matrix", "subarray", "substring", "in place", "big o", "travers*", "graph",
)
_DESIGN = (
    "design a", "design an", "design the", "design for", "system design", "architecture*",
    "scalab*", "scale", "million users", "billion", "load balancer", "sharding", "high availability",
    "microservice*", "throughput", "how would you build", "url shortener", "rate limiter",
    "distributed", "fault tolerant", "news feed", "timeline", "ride sharing",
)


def _has(t: str, kw: str) -> bool:
    """Whole-word match ('graph' must not hit 'graphql'); a trailing '*' allows a longer word."""
    pat = r"\b" + re.escape(kw[:-1]) if kw.endswith("*") else r"\b" + re.escape(kw) + r"\b"
    return re.search(pat, t) is not None


# Imperatives that make a complete question even in two words ("Define idempotency").
_IMPERATIVES = {"define", "explain", "describe", "compare", "design", "implement", "reverse",
                "sort", "solve", "optimize", "optimise"}


@dataclass(frozen=True)
class DetectedQuestion:
    text: str
    question_type: QuestionType


def normalise(text: str) -> str:
    """Lowercase, drop punctuation (keeping '?'), collapse spaces, strip leading fillers."""
    t = text.lower().replace("’", "'")
    t = re.sub(r"[^\w\s'?]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    words = t.split(" ")
    i = 0
    # Strip fillers, but never eat a real starter: "you" only counts as filler before another filler.
    while i < len(words) - 1 and words[i].strip("?") in _FILLERS:
        if words[i] == "you" and not (i + 1 < len(words) and words[i + 1] in _FILLERS):
            break
        i += 1
    t = " ".join(words[i:])
    m = _WRAPPERS.match(t)
    return m.group(1) if m else t


def _starts_like_question(t: str) -> bool:
    """True if `t` opens with a question starter; a trailing '*' marks a stem (prefix match)."""
    for st in _STARTERS:
        pat = "^" + re.escape(st[:-1]) if st.endswith("*") else "^" + re.escape(st) + r"\b"
        if re.match(pat, t):
            return True
    return False


def _classify(t: str) -> QuestionType:
    if any(_has(t, k) for k in _SMALL_TALK):
        return "small_talk"
    if any(_has(t, k) for k in _BEHAVIORAL):
        return "behavioral"
    design = sum(_has(t, k) for k in _DESIGN)
    coding = sum(_has(t, k) for k in _CODING)
    if re.match(r"^(implement|write|code|reverse|sort|solve)\b", t):
        coding += 2
    if re.match(r"^design\b", t):
        design += 2
    if design > coding:
        return "system_design"
    if coding > 0:
        return "coding"
    return "technical"


def _detect_one(text: str) -> DetectedQuestion | None:
    raw = text.strip()
    t = normalise(raw)
    words = t.replace("?", "").split()
    if len(words) < (2 if words and words[0] in _IMPERATIVES else 3):
        return None
    if not (raw.endswith("?") or t.endswith("?") or _starts_like_question(t)):
        return None
    return DetectedQuestion(text=raw, question_type=_classify(t))


_SENTENCE_SPLIT = re.compile(r"(?<=[.?!])\s+")


def detect_question(text: str) -> DetectedQuestion | None:
    """Return the question and its type, or None if the utterance isn't a question.

    A turn can hold several sentences ("Thanks for that. Now tell me about a time ..."). The
    last run of consecutive question sentences is returned, without the statements around it.
    """
    raw = text.strip()
    sentences = [s for s in _SENTENCE_SPLIT.split(raw) if s.strip()]
    if len(sentences) > 1:
        flags = [_detect_one(s) is not None for s in sentences]
        if any(flags):
            last = max(i for i, f in enumerate(flags) if f)
            start = last
            while start > 0 and flags[start - 1]:
                start -= 1
            joined = " ".join(sentences[start:last + 1])
            return DetectedQuestion(text=joined, question_type=_classify(normalise(joined)))
    return _detect_one(raw)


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
