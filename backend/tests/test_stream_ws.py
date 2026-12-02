import json

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.stt.base import SttEvent
from app.stt.fake import FakeStt
from app.ws import stream as stream_mod


def _client(script, monkeypatch):
    fake = FakeStt(script)
    monkeypatch.setattr("app.main.make_stt", lambda _cfg: fake)
    return TestClient(create_app(Settings(stt_provider="fake"))), fake


def _collect(ws, n):
    return [json.loads(ws.receive_text()) for _ in range(n)]


def test_health(monkeypatch):
    client, _ = _client([], monkeypatch)
    assert client.get("/health").json()["status"] == "ok"


def test_interviewer_question_is_detected(monkeypatch):
    script = [SttEvent("Tell me about a time you handled conflict.", True, True)]
    client, fake = _client(script, monkeypatch)
    with client.websocket_connect("/ws/stream?speaker=interviewer") as ws:
        ws.send_bytes(b"\x00" * 3200)
        msgs = _collect(ws, 3)
    types = [m["type"] for m in msgs]
    assert "transcript" in types and "question" in types and "latency" in types
    q = next(m for m in msgs if m["type"] == "question")
    assert q["question_type"] == "behavioral"
    assert fake.received_bytes == 3200


def test_user_speech_never_triggers_questions(monkeypatch):
    script = [SttEvent("Why do you want this role?", True, True)]
    client, _ = _client(script, monkeypatch)
    with client.websocket_connect("/ws/stream?speaker=user") as ws:
        ws.send_bytes(b"\x00" * 3200)
        msgs = _collect(ws, 2)  # latency + transcript only
    assert all(m["type"] != "question" for m in msgs)
    assert any(m["type"] == "transcript" and m["speaker"] == "user" for m in msgs)


def test_module_imports():
    assert stream_mod.handle_stream
