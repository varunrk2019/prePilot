"""Tiny per-stage latency tracer, used to enforce the <2s question-to-answer budget."""
from __future__ import annotations

import time
from collections.abc import Callable


class LatencyTracer:
    def __init__(self, clock: Callable[[], float] = time.perf_counter) -> None:
        self._clock = clock
        self._marks: dict[str, float] = {}

    def mark(self, name: str) -> None:
        self._marks[name] = self._clock()

    def between(self, start: str, end: str) -> float | None:
        """Milliseconds between two marks, or None if either is missing."""
        if start not in self._marks or end not in self._marks:
            return None
        return (self._marks[end] - self._marks[start]) * 1000.0

    def reset(self) -> None:
        self._marks.clear()
