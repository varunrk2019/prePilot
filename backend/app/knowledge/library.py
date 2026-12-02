"""Curated reference library: retrieval of the few cards relevant to a question."""
from __future__ import annotations

import math
import re
from collections import Counter

from app.knowledge.card import Card
from app.knowledge.cards_ai import AI_CARDS
from app.knowledge.cards_core import DB_CARDS, JAVA_CARDS
from app.knowledge.cards_design import ALGO_CARDS, HLD_CARDS, LLD_CARDS
from app.rag.retrieve import tokenize

ALL_CARDS: list[Card] = [*AI_CARDS, *JAVA_CARDS, *DB_CARDS, *ALGO_CARDS, *HLD_CARDS, *LLD_CARDS]
TOPICS = {"ai", "java", "database", "algorithms", "system_design", "lld"}

# Speech-to-text spells technical terms in many ways; map the common ones to canonical words.
_CANON = [
    (r"\blang[\s-]?chain\b", "langchain"), (r"\blang[\s-]?graph\b", "langgraph"),
    (r"\bl\.?\s?l\.?\s?ms?\b", "llm"), (r"\ba\.?\s?i\b", "ai"), (r"\br\.?\s?a\.?\s?g\b", "rag"),
    (r"\bm\.?\s?c\.?\s?p\b", "mcp"), (r"\bj\.?\s?v\.?\s?m\b", "jvm"), (r"\bno\s?sequel\b", "nosql"),
    (r"\bsequel\b", "sql"), (r"\bs\.?\s?q\.?\s?l\b", "sql"), (r"\bh\.?\s?l\.?\s?d\b", "hld"),
    (r"\bl\.?\s?l\.?\s?d\b", "lld"), (r"\bhigh[\s-]level design\b", "high level design hld system design"),
    (r"\blow[\s-]level design\b", "low level design lld"), (r"\bkafka\b", "kafka"),
    (r"\bhash\s?map\b", "hashmap"), (r"\bg\.?\s?p\.?\s?t\b", "gpt"),
    (r"\bn\s?(?:\+|plus)\s?(?:1|one)\b", "n+1"), (r"\bsolid\s+principles?\b", "solid principles"),
]
# Words that appear in many questions but say nothing about the topic.
_QUERY_STOP = {
    "explain", "describe", "difference", "between", "versus", "vs", "work", "works", "working",
    "internally", "internals", "mean", "means", "definition", "define", "example", "examples",
    "understand", "please", "thing", "things", "use", "used", "using", "way", "ways", "good",
    "best", "pros", "cons", "talk", "tell", "know", "can", "could", "would", "should", "does",
    "happen", "happens", "really", "actually", "basically", "kind", "sort", "simple", "simply",
}
# Question type -> the card topic it most likely wants (a mild boost, not a filter).
_TYPE_TOPIC = {"ai": "ai", "java": "java", "database": "database", "coding": "algorithms",
               "system_design": "system_design", "lld": "lld"}
_CANON_RE = [(re.compile(p, re.IGNORECASE), r) for p, r in _CANON]

_SUFFIXES = ("ations", "ation", "ating", "ated", "ates", "ate", "ings", "ing", "izes", "ized", "ize",
             "ises", "ised", "ise", "ed", "es", "s")


def _stem(tok: str) -> str:
    """Crude stemmer so paginate/pagination/paginating and operate/operation line up."""
    for suf in _SUFFIXES:
        if tok.endswith(suf) and len(tok) - len(suf) >= 5:
            return tok[: -len(suf)]
    return tok


def _toks(text: str) -> list[str]:
    return [_stem(t) for t in tokenize(text)]


# Title and keyword aliases are curated topic terms: they count 4x in scoring and a card must hit
# at least one of them to be returned (body-only matches are too easy to trigger by accident).
_FIELD_WEIGHT = 4
_INDEX: list[tuple[Card, list[str], set[str]]] = []
for _card in ALL_CARDS:
    _head = _toks(f"{_card.title} {_card.keywords}")
    _INDEX.append((_card, _head * _FIELD_WEIGHT + _toks(_card.body), set(_head)))
_DF: Counter[str] = Counter()
for _c, _t, _h in _INDEX:
    _DF.update(set(_t))
_AVG = sum(len(t) for _, t, _h in _INDEX) / len(_INDEX)


def canonicalise(text: str) -> str:
    out = text
    for rx, rep in _CANON_RE:
        out = rx.sub(rep, out)
    return out


def rank_cards(query: str, k: int = 2, min_score: float = 3.0,
               qtype: str | None = None) -> list[tuple[Card, float]]:
    """Top-k cards by BM25 over title+keywords+body; cards under `min_score` are dropped."""
    q = {_stem(t) for t in tokenize(canonicalise(query)) if t not in _QUERY_STOP}
    prefer = _TYPE_TOPIC.get(qtype or "")
    if not q:
        return []
    n = len(_INDEX)
    scored: list[tuple[Card, float]] = []
    for card, toks, head in _INDEX:
        if not (q & head):
            continue  # no title/keyword hit: not about this topic
        tf = Counter(toks)
        s = 0.0
        for term in q:
            if term not in tf:
                continue
            idf = math.log(1 + (n - _DF[term] + 0.5) / (_DF[term] + 0.5))
            s += idf * tf[term] * 2.5 / (tf[term] + 1.5 * (0.25 + 0.75 * len(toks) / _AVG))
        if prefer and card.topic == prefer:
            s *= 1.4
        if s >= min_score:
            scored.append((card, s))
    scored.sort(key=lambda x: (-x[1], x[0].id))
    return scored[:k]


def notes_for(query: str, k: int = 2, qtype: str | None = None) -> list[Card]:
    return [c for c, _ in rank_cards(query, k=k, qtype=qtype)]
