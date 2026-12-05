from __future__ import annotations

import json
import re

from app.llm.base import LlmClient
from app.llm.errors import friendly


async def complete(llm: LlmClient, *, system: str, user: str, model: str, max_tokens: int = 800,
                   image_b64: str | None = None, image_media_type: str = "image/png") -> str:
    """Collect a streamed answer into one string ('' if the provider failed)."""
    parts: list[str] = []
    async for tok in llm.stream(system=system, user=user, model=model, max_tokens=max_tokens,
                                image_b64=image_b64, image_media_type=image_media_type):
        parts.append(tok)
    return "".join(parts).strip()


def extract_json(text: str) -> dict | None:
    """Pull the first JSON object out of model output (handles code fences / prose)."""
    m = re.search(r"\{.*\}", text, re.DOTALL)
    if not m:
        return None
    try:
        obj = json.loads(m.group(0))
    except json.JSONDecodeError:
        return None
    return obj if isinstance(obj, dict) else None


def failure_text(llm: LlmClient) -> str:
    """Why the last call produced nothing, in plain words (provider clients record a short reason)."""
    return friendly(getattr(llm, "last_error", None))
