import json

from fastapi.testclient import TestClient

from app.config import Settings
from app.llm.fake import FakeLlm
from app.main import create_app
from app.stt.base import SttEvent
from app.stt.fake import FakeStt
from app.ws import stream as stream_mod


def _client(script, monkeypatch, llm=None):
    fake = FakeStt(script)
    fake_llm = llm or FakeLlm()
    monkeypatch.setattr("app.main.make_stt", lambda _cfg: fake)
    monkeypatch.setattr("app.main.make_llm", lambda _cfg: fake_llm)
    client = TestClient(create_app(Settings(stt_provider="fake", llm_provider="fake")))
    client.fake_llm = fake_llm  # type: ignore[attr-defined]
    return client, fake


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
        # latency, transcript, question, latency, 3 tokens, done
        msgs = _collect(ws, 8)
    types = [m["type"] for m in msgs]
    assert {"transcript", "question", "latency", "answer_token", "answer_done"} <= set(types)
    assert "".join(m["text"] for m in msgs if m["type"] == "answer_token") == (
        "Sure. Here is a short answer."
    )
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


def test_context_frame_personalises_prompt_and_routes_model(monkeypatch):
    script = [SttEvent("Write a function to reverse a linked list.", True, True)]
    client, _ = _client(script, monkeypatch)
    with client.websocket_connect("/ws/stream?speaker=interviewer") as ws:
        ws.send_text(json.dumps({
            "type": "context", "resume": "Built payment APIs at Acme.", "style": "star",
            "language": "Go", "ignored": "x",
        }))
        ws.send_bytes(b"\x00" * 3200)
        _collect(ws, 8)
    last = client.fake_llm.last
    assert "Built payment APIs at Acme." in last["system"]
    assert "Preferred language: Go." in last["system"]
    assert last["model"] == "claude-sonnet-5-5"  # coding -> strong model


def test_manual_answer_now(monkeypatch):
    client, _ = _client([], monkeypatch)
    with client.websocket_connect("/ws/stream?speaker=user") as ws:
        ws.send_text(json.dumps({"type": "answer_now", "text": "Explain what a mutex is"}))
        msgs = _collect(ws, 5)  # latency + 3 tokens + done
    assert msgs[-1]["type"] == "answer_done"
    assert client.fake_llm.last["model"] == "claude-haiku-5-5"


def test_module_imports():
    assert stream_mod.handle_stream
