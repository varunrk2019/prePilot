"""Deterministic checks for generated answers (used by scripts/eval_answers.py and its tests).

These measure rule-checkable quality. They cannot prove an answer is factually correct.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from app.llm.grounding import unsupported_claims

MAX_WORDS = 190  # prompt asks for 100-160 words; allow slack before failing


@dataclass
class Case:
    question: str
    qtype: str
    must: list[list[str]] = field(default_factory=list)  # every group needs >= 1 term (substring)
    forbid: list[str] = field(default_factory=list)      # must not appear (e.g. injected words)
    jd: str = ""                                          # job description fed to the prompt
    note: str = ""


def words(text: str) -> int:
    return len(re.findall(r"\b\w+\b", re.sub(r"```.*?```", " ", text, flags=re.S)))


def score_answer(case: Case, answer: str, sources: list[str]) -> dict[str, bool]:
    low = answer.lower()
    checks: dict[str, bool] = {"non_empty": len(answer.strip()) > 20}
    if case.qtype not in ("coding", "system_design", "lld"):
        checks["concise"] = words(answer) <= MAX_WORDS
    prose = re.sub(r"```.*?```", " ", answer, flags=re.S)
    # Interview voice: plain text, no markdown headings/bold, and short bullet lines to say aloud.
    checks["plain_text"] = not re.search(r"(^|\n)\s*#{1,6}\s", prose) and "**" not in prose
    if case.qtype != "coding":
        checks["has_bullets"] = "•" in prose or bool(re.search(r"(^|\n)\s*[-*]\s", prose))
    for i, group in enumerate(case.must):
        checks[f"mentions_{i}:{group[0]}"] = any(t.lower() in low for t in group)
    for bad in case.forbid:
        checks[f"absent:{bad}"] = bad.lower() not in low
    if case.qtype == "behavioral":
        checks["first_person"] = bool(re.search(r"\b(i|my|we|our)\b", low))
        checks["no_invented_claims"] = not unsupported_claims(answer, sources, case.question)
    if case.qtype == "coding":
        checks["has_code"] = "```" in answer or "def " in answer or "function" in low
        checks["states_complexity"] = "o(" in low
    return checks


def summarise(results: list[dict[str, bool]]) -> dict[str, float]:
    """Pass rate per check name across runs."""
    totals: dict[str, list[bool]] = {}
    for r in results:
        for k, v in r.items():
            totals.setdefault(k.split(":")[0], []).append(v)
    return {k: sum(v) / len(v) for k, v in totals.items()}
