from app.lib.latency import LatencyTracer


def test_between_marks():
    t = iter([1.0, 1.25])
    tracer = LatencyTracer(clock=lambda: next(t))
    tracer.mark("a")
    tracer.mark("b")
    assert tracer.between("a", "b") == pytest.approx(250.0)


def test_missing_mark_returns_none():
    tracer = LatencyTracer()
    tracer.mark("a")
    assert tracer.between("a", "nope") is None


import pytest  # noqa: E402
