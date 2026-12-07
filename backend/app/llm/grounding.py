"""Flag claims in a generated answer that the candidate's own documents do not support.

A mitigation, not a proof: it catches invented numbers and invented names (employers, projects,
tools) in first-person experience answers. It cannot judge whether a sentence is *true*.
"""
from __future__ import annotations

import re

# Questions aimed at the candidate's own experience: answers to these are checked against the résumé.
ABOUT_YOU = re.compile(
    r"\b(your|you've|you have|you (?:built|used|worked|implemented|did|designed|led|handled|managed|"
    r"developed|wrote|deployed|chose|decided|picked|tested|migrated|owned))\b", re.IGNORECASE)

_WORD_UNITS = (r"(?:k|m|b|x|years?|months?|weeks?|days?|hours?|people|users|engineers|devs|teams?|"
               r"customers|requests|million|billion|percent)\b")
_NUM = re.compile(rf"(\$?\d[\d,]*(?:\.\d+)?)\s?(%|{_WORD_UNITS})?", re.I)
_WORD = re.compile(r"\b[A-Z][A-Za-z0-9&+#.-]*[A-Za-z0-9+#]\b|\b[A-Z]\b")

# Capitalised words that are not claims: pronouns, STAR labels, sentence glue, calendar words.
_IGNORE = {
    "i", "i'm", "i've", "i'll", "i'd", "situation", "task", "action", "result", "results", "the",
    "a", "an", "we", "my", "our", "in", "on", "at", "it", "this", "that", "then", "so", "but",
    "and", "after", "before", "when", "while", "if", "as", "for", "to", "from", "with", "by",
    "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday", "january",
    "february", "march", "april", "may", "june", "july", "august", "september", "october",
    "november", "december", "star", "english", "yes", "no", "first", "second", "third", "one",
    "two", "once", "since", "because", "however", "also", "next", "finally", "overall", "key",
    "outcome", "learned", "lesson", "what", "why", "how", "who", "which", "there", "they", "he",
    "she", "you", "your", "his", "her", "their", "its", "all", "each", "both", "some", "any",
    "ok", "okay", "sure", "great", "good", "now", "today", "here", "ai", "api", "apis",
}


_UNIT_MAP = {"percent": "%", "million": "m", "billion": "b", "devs": "person", "dev": "person",
             "engineers": "person", "engineer": "person", "people": "person"}


def _norm_num(raw: str) -> str:
    return raw.replace(",", "").replace("$", "").lstrip("0") or "0"


def _unit_norm(unit: str, dollar: bool) -> str:
    u = unit.lower()
    u = _UNIT_MAP.get(u, u)
    if u.endswith("s") and u not in ("%",):
        u = u[:-1]  # years -> year, users -> user
    return ("$" + u) if dollar else u


def _pairs(text: str) -> set[tuple[str, str]]:
    """(value, unit) for every number in `text`; unit is '' when none follows."""
    return {(_norm_num(m.group(1)), _unit_norm(m.group(2) or "", "$" in m.group(1)))
            for m in _NUM.finditer(text)}


def unsupported_claims(answer: str, sources: list[str], question: str = "") -> list[str]:
    """Return numbers and names in `answer` that appear in none of `sources` or the question."""
    haystack = " ".join(sources + [question]).lower()
    known = _pairs(haystack)
    known_values = {v for v, _ in known}
    flagged: list[str] = []

    for m in _NUM.finditer(answer):
        num = m.group(1)
        unit = (m.group(2) or "").strip()
        value = _norm_num(num)
        dollar = "$" in num
        significant = bool(unit) or dollar or (value.isdigit() and int(value) >= 10)
        if not significant:
            continue
        if unit or dollar:
            supported = (value, _unit_norm(unit, dollar)) in known
        else:
            supported = value in known_values
        if supported:
            continue
        label = f"{num}{unit}" if unit == "%" else f"{num} {unit}".strip()
        if label not in flagged:
            flagged.append(label)

    for m in _WORD.finditer(answer):
        word = m.group(0)
        start = m.start()
        before = answer[:start].rstrip()
        at_sentence_start = (not before) or before[-1] in ".!?:\n-•*#" or before.endswith("\n")
        if at_sentence_start:
            # A sentence-initial capital carries no information (names there are a known miss).
            continue
        if word.lower().strip(".") in _IGNORE:
            continue
        if word.lower().rstrip(".") in haystack:
            continue
        if word not in flagged:
            flagged.append(word)
    return flagged
