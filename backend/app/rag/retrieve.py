from __future__ import annotations

import math
import re
from collections import Counter

_TOKEN = re.compile(r"[a-z0-9+#.]+")
_STOP = {"the", "a", "an", "and", "or", "of", "to", "in", "on", "for", "with", "is", "are", "was",
         "were", "be", "you", "your", "i", "me", "my", "we", "it", "that", "this", "at", "as",
         "do", "did", "have", "has", "how", "what", "why", "when", "tell", "about"}


def tokenize(text: str) -> list[str]:
    return [t for t in _TOKEN.findall(text.lower()) if t not in _STOP]


def bm25_rank(query: str, docs: list[str], k: int = 4, k1: float = 1.5, b: float = 0.75) -> list[int]:
    """Indices of the top-k docs by BM25 score (only docs with a positive score)."""
    q = tokenize(query)
    if not q or not docs:
        return []
    toks = [tokenize(d) for d in docs]
    avg = (sum(len(t) for t in toks) / len(toks)) or 1.0
    df: Counter[str] = Counter()
    for t in toks:
        df.update(set(t))
    n = len(docs)
    scores: list[tuple[float, int]] = []
    for i, t in enumerate(toks):
        tf = Counter(t)
        s = 0.0
        for term in set(q):
            if term not in tf:
                continue
            idf = math.log(1 + (n - df[term] + 0.5) / (df[term] + 0.5))
            s += idf * tf[term] * (k1 + 1) / (tf[term] + k1 * (1 - b + b * len(t) / avg))
        if s > 0:
            scores.append((s, i))
    scores.sort(key=lambda x: (-x[0], x[1]))
    return [i for _, i in scores[:k]]
