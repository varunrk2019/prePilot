"""Scripted STT provider for tests and offline demos.

Emits one scripted event every `bytes_per_event` bytes of audio received (default: every chunk),
so a live demo with STT_PROVIDER=fake still shows transcripts and triggers questions.
"""
from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator

from app.stt.base import SttEvent

DEMO_SCRIPT = [
    "Tell me about yourself and your most relevant experience.",
    "Tell me about a time you handled a conflict in your team.",
    "How would you design a URL shortener that scales?",
]


class FakeStt:
    def __init__(self, script: list[SttEvent] | None = None, bytes_per_event: int = 1) -> None:
        self._script = list(script or [])
        self._every = max(1, bytes_per_event)
        self._pending = 0
        self._queue: asyncio.Queue[SttEvent | None] = asyncio.Queue()
        self.received_bytes = 0

    @classmethod
    def demo(cls, bytes_per_event: int = 96000) -> FakeStt:
        return cls([SttEvent(t, True, True) for t in DEMO_SCRIPT], bytes_per_event)

    async def start(self) -> None:
        return None

    async def send_audio(self, chunk: bytes) -> None:
        self.received_bytes += len(chunk)
        self._pending += len(chunk)
        while self._pending >= self._every and self._script:
            self._pending -= self._every
            await self._queue.put(self._script.pop(0))
        if not self._script:
            self._pending = 0

    async def events(self) -> AsyncIterator[SttEvent]:  # type: ignore[override]
        while True:
            ev = await self._queue.get()
            if ev is None:
                return
            yield ev

    async def close(self) -> None:
        await self._queue.put(None)
