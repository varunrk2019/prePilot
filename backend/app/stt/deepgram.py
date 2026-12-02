"""Deepgram live-streaming STT over WebSocket. The API key stays server-side."""
from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from urllib.parse import urlencode

import websockets

from app.config import ConfigError
from app.stt.base import SttEvent


class DeepgramStt:
    def __init__(
        self,
        api_key: str,
        model: str = "nova-3",
        language: str = "en",
        sample_rate: int = 16000,
        endpointing_ms: int = 700,
    ) -> None:
        if not api_key:
            raise ConfigError(
                "Speech-to-text is not configured: add DEEPGRAM_API_KEY to your .env file "
                "(or set STT_PROVIDER=fake for the offline demo), then restart the backend."
            )
        self._api_key = api_key
        self._params = {
            "model": model,
            "language": language,
            "encoding": "linear16",
            "sample_rate": sample_rate,
            "channels": 1,
            "interim_results": "true",
            "smart_format": "true",
            "endpointing": endpointing_ms,
        }
        self._ws: websockets.ClientConnection | None = None

    async def start(self) -> None:
        url = "wss://api.deepgram.com/v1/listen?" + urlencode(self._params)
        self._ws = await websockets.connect(
            url, additional_headers={"Authorization": f"Token {self._api_key}"}
        )

    async def send_audio(self, chunk: bytes) -> None:
        if self._ws is not None:
            await self._ws.send(chunk)

    async def events(self) -> AsyncIterator[SttEvent]:  # type: ignore[override]
        assert self._ws is not None, "start() must be called first"
        try:
            async for raw in self._ws:
                if isinstance(raw, bytes):
                    continue
                ev = parse_deepgram_message(json.loads(raw))
                if ev is not None:
                    yield ev
        except websockets.ConnectionClosed:
            return

    async def close(self) -> None:
        if self._ws is not None:
            try:
                await self._ws.send(json.dumps({"type": "CloseStream"}))
            except Exception:  # noqa: BLE001 - best-effort shutdown
                pass
            await asyncio.shield(self._ws.close())


def parse_deepgram_message(msg: dict) -> SttEvent | None:
    """Turn a Deepgram `Results` message into an SttEvent (None for other message types)."""
    if msg.get("type") != "Results":
        return None
    try:
        text = msg["channel"]["alternatives"][0]["transcript"]
    except (KeyError, IndexError, TypeError):
        return None
    if not text.strip():
        return None
    return SttEvent(
        text=text.strip(),
        is_final=bool(msg.get("is_final")),
        speech_final=bool(msg.get("speech_final")),
    )
