from __future__ import annotations

from collections.abc import AsyncIterator

GENERIC = ["Sure. ", "Here is ", "a short answer."]


def _smart(system: str) -> list[str]:
    """Offline demo responses chosen by the kind of request."""
    if "Reply with ONLY a JSON object" in system:
        return ['{"structure": 4, "relevance": 5, "clarity": 3, ',
                '"tips": ["Lead with the result", "Add one concrete number"]}']
    if "preparing questions about a candidate" in system:
        return ['{"points": [{"point": "Led a Kafka migration for 12 services", ',
                '"why_asked": "Shows ownership and scale", ',
                '"followups": ["Why Kafka over RabbitMQ?", "How did you handle ordering?", "What went wrong?"], ',
                '"concepts": ["Kafka partitions", "idempotent consumers"], ',
                '"missing": ["What was your exact role?", "What were the before and after metrics?"]}]}']
    if "Ask exactly ONE question" in system:
        return ["Tell me about a challenging project you shipped end to end."]
    if "summarise a recorded" in system:
        return ["The candidate described relevant experience. Strong points: clear examples. ",
                "To improve: add measurable results."]
    if "screenshot" in system:
        return ["Use a hash map for O(n) lookups, then return the pair of indices."]
    return GENERIC


class FakeLlm:
    """Deterministic LLM for tests/offline demos. Records the last call.

    With explicit `tokens` it always replies with them; otherwise it replies by request type.
    """

    def __init__(self, tokens: list[str] | None = None) -> None:
        self.tokens = tokens
        self.last: dict[str, str | int | bool] = {}

    async def stream(  # type: ignore[override]
        self,
        *,
        system: str,
        user: str,
        model: str,
        max_tokens: int,
        image_b64: str | None = None,
        image_media_type: str = "image/png",
    ) -> AsyncIterator[str]:
        self.last = {
            "system": system, "user": user, "model": model, "max_tokens": max_tokens,
            "has_image": image_b64 is not None,
        }
        for t in (self.tokens if self.tokens is not None else _smart(system)):
            yield t
