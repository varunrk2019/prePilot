"""Scripted STT provider for tests and offline demos. Emits one scripted event per audio chunk."""
from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator

from app.stt.base import SttEvent


class FakeStt:
    def __init__(self, script: list[SttEvent] | None = None) -> None:
        self._script = list(script or [])
        self._queue: asyncio.Queue[SttEvent | None] = asyncio.Queue()
        self.received_bytes = 0

    async def start(self) -> None:
        return None

    async def send_audio(self, chunk: bytes) -> None:
        self.received_bytes += len(chunk)
        if self._script:
            await self._queue.put(self._script.pop(0))

    async def events(self) -> AsyncIterator[SttEvent]:  # type: ignore[override]
        while True:
            ev = await self._queue.get()
            if ev is None:
                return
            yield ev

    async def close(self) -> None:
        await self._queue.put(None)
