from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Protocol


class LlmClient(Protocol):
    def stream(
        self,
        *,
        system: str,
        user: str,
        model: str,
        max_tokens: int,
        image_b64: str | None = None,
        image_media_type: str = "image/png",
    ) -> AsyncIterator[str]:
        """Yield answer text deltas. Must never raise on provider errors; just end the stream."""
        ...
