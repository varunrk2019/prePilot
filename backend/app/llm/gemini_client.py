"""Streaming Google Gemini client (REST + SSE). The key stays server-side and goes in a header,
never in the URL, so it cannot leak into logs.

Never raises on provider errors: it records a short reason in `last_error` and ends the stream.
"""
from __future__ import annotations

import json
import logging
import re
from collections.abc import AsyncIterator

import httpx

from app.config import ConfigError
from app.llm.errors import reason_for_status

log = logging.getLogger("preppilot.llm")
API_ROOT = "https://generativelanguage.googleapis.com/v1beta/models"
_MODEL_OK = re.compile(r"^[A-Za-z0-9._-]{1,80}$")


def parse_gemini_event(data: str) -> tuple[str | None, str | None]:
    """Return (text, problem) from one SSE `data:` payload. Thought parts are never shown."""
    try:
        obj = json.loads(data)
    except json.JSONDecodeError:
        return None, None
    if not isinstance(obj, dict):
        return None, None
    block = (obj.get("promptFeedback") or {}).get("blockReason")
    cands = obj.get("candidates") or []
    if not cands:
        return None, "blocked" if block else None
    parts = (cands[0].get("content") or {}).get("parts") or []
    text = "".join(p["text"] for p in parts
                   if isinstance(p, dict) and isinstance(p.get("text"), str) and not p.get("thought"))
    if not text and cands[0].get("finishReason") in ("SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST"):
        return None, "blocked"
    return (text or None), None


class GeminiLlm:
    def __init__(self, api_key: str, thinking_level: str = "", timeout_s: float = 45.0,
                 transport: httpx.AsyncBaseTransport | None = None) -> None:
        if not api_key:
            raise ConfigError(
                "The AI model is not configured: add GEMINI_API_KEY to your .env file "
                "(free key at aistudio.google.com/apikey), or set LLM_PROVIDER=fake for the offline "
                "demo, then restart the backend."
            )
        self._headers = {"x-goog-api-key": api_key, "content-type": "application/json"}
        self._thinking = thinking_level.strip()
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
        if not _MODEL_OK.match(model):
            self.last_error = "not_found"
            return
        parts: list[dict] = []
        if image_b64:
            parts.append({"inlineData": {"mimeType": image_media_type, "data": image_b64}})
        parts.append({"text": user})
        gen: dict = {"maxOutputTokens": max_tokens}
        if self._thinking:  # optional: lower thinking effort for faster first words
            gen["thinkingConfig"] = {"thinkingLevel": self._thinking}
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": parts}],
            "generationConfig": gen,
        }
        url = f"{API_ROOT}/{model}:streamGenerateContent?alt=sse"
        got_text = False
        try:
            async with httpx.AsyncClient(timeout=self._timeout, transport=self._transport) as client:
                async with client.stream("POST", url, headers=self._headers, json=body) as resp:
                    if resp.status_code != 200:
                        log.error("llm http status %s", resp.status_code)
                        self.last_error = reason_for_status(resp.status_code)
                        return
                    async for line in resp.aiter_lines():
                        if not line.startswith("data:"):
                            continue
                        text, problem = parse_gemini_event(line[5:].strip())
                        if problem:
                            self.last_error = problem
                        if text:
                            got_text = True
                            yield text
        except httpx.TimeoutException:
            log.error("llm stream timed out")
            self.last_error = "timeout"
            return
        except Exception as exc:  # noqa: BLE001 - never leak provider errors/secrets
            log.error("llm stream failed: %s", type(exc).__name__)
            self.last_error = "network"
            return
        if not got_text and self.last_error is None:
            self.last_error = "empty"
