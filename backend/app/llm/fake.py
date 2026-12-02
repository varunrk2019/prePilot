from __future__ import annotations

from collections.abc import AsyncIterator


class FakeLlm:
    """Deterministic LLM for tests/offline demos. Records the last call."""

    def __init__(self, tokens: list[str] | None = None) -> None:
        self.tokens = tokens if tokens is not None else ["Sure. ", "Here is ", "a short answer."]
        self.last: dict[str, str | int] = {}

    async def stream(  # type: ignore[override]
        self, *, system: str, user: str, model: str, max_tokens: int
    ) -> AsyncIterator[str]:
        self.last = {"system": system, "user": user, "model": model, "max_tokens": max_tokens}
        for t in self.tokens:
            yield t
