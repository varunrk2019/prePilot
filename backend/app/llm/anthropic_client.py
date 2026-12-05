"""Streaming Anthropic Messages API client (httpx + SSE). Key stays server-side.

Never raises on provider errors: logs the exception class only and ends the stream.
"""
from __future__ import annotations

import json
import logging
from collections.abc import AsyncIterator

import httpx

from app.config import ConfigError
from app.llm.errors import reason_for_status

log = logging.getLogger("preppilot.llm")
API_URL = "https://api.anthropic.com/v1/messages"


def parse_sse_text_delta(data: str) -> str | None:
    """Extract text from one SSE `data:` payload, or None for non-text events."""
    try:
        obj = json.loads(data)
    except json.JSONDecodeError:
        return None
    if obj.get("type") != "content_block_delta":
        return None
    delta = obj.get("delta", {})
    if delta.get("type") != "text_delta":
        return None
    return delta.get("text")


class AnthropicLlm:
    def __init__(self, api_key: str, timeout_s: float = 30.0,
                 transport: httpx.AsyncBaseTransport | None = None) -> None:
        if not api_key:
            raise ConfigError(
                "The AI model is not configured: add ANTHROPIC_API_KEY to your .env file "
                "(or set LLM_PROVIDER=fake for the offline demo), then restart the backend."
            )
        self._headers = {
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        self._timeout = timeout_s
        self._transport = transport
        self.last_error: str | None = None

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
        self.last_error = None
        content: str | list[dict] = user
        if image_b64:
            content = [
                {"type": "image", "source": {"type": "base64", "media_type": image_media_type,
                                              "data": image_b64}},
                {"type": "text", "text": user},
            ]
        body = {
            "model": model,
            "max_tokens": max_tokens,
            "stream": True,
            "system": system,
            "messages": [{"role": "user", "content": content}],
        }
        try:
            async with httpx.AsyncClient(timeout=self._timeout, transport=self._transport) as client:
                async with client.stream("POST", API_URL, headers=self._headers, json=body) as resp:
                    if resp.status_code != 200:
                        log.error("llm http status %s", resp.status_code)
                        self.last_error = reason_for_status(resp.status_code)
                        return
                    async for line in resp.aiter_lines():
                        if not line.startswith("data:"):
                            continue
                        text = parse_sse_text_delta(line[5:].strip())
                        if text:
                            yield text
        except httpx.TimeoutException:
            log.error("llm stream timed out")
            self.last_error = "timeout"
            return
        except Exception as exc:  # noqa: BLE001 - never leak provider errors/secrets
            log.error("llm stream failed: %s", type(exc).__name__)
            self.last_error = "network"
            return
