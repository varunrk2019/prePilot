from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Card:
    id: str
    topic: str       # ai | java | database | algorithms | system_design | lld
    title: str
    keywords: str    # aliases and ASR spellings, matched by the retriever
    body: str        # accurate bullet notes for the model to paraphrase in spoken words
