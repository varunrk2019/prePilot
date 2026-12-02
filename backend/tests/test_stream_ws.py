import json

import pytest
from starlette.websockets import WebSocketDisconnect

from app.stt.base import SttEvent


def _collect(ws, n):
    return [json.loads(ws.receive_text()) for _ in range(n)]


def test_health(make_client):
    assert make_client().get("/health").json()["status"] == "ok"


def test_ws_rejects_bad_token(make_client):
    client = make_client()
    with pytest.raises(WebSocketDisconnect), client.websocket_connect("/ws/stream?token=nope"):
        pass


def test_interviewer_question_is_detected_and_answered(make_client):
    client = make_client([SttEvent("Tell me about a time you handled conflict.", True, True)])
    with client.websocket_connect("/ws/stream?speaker=interviewer&token=s3cret") as ws:
        ws.send_bytes(b"\x00" * 3200)
        msgs = _collect(ws, 8)  # latency, transcript, question, latency, 3 tokens, done
    types = {m["type"] for m in msgs}
    assert {"transcript", "question", "latency", "answer_token", "answer_done"} <= types
    assert "".join(m["text"] for m in msgs if m["type"] == "answer_token") == (
        "Sure. Here is a short answer."
    )
    q = next(m for m in msgs if m["type"] == "question")
    assert q["question_type"] == "behavioral"


def test_user_speech_never_triggers_questions(make_client):
    client = make_client([SttEvent("Why do you want this role?", True, True)])
    with client.websocket_connect("/ws/stream?speaker=user&token=s3cret") as ws:
        ws.send_bytes(b"\x00" * 3200)
        msgs = _collect(ws, 2)
    assert all(m["type"] != "question" for m in msgs)


def test_context_frame_personalises_prompt_and_routes_model(make_client):
    client = make_client([SttEvent("Write a function to reverse a linked list.", True, True)])
    with client.websocket_connect("/ws/stream?speaker=interviewer&token=s3cret") as ws:
        ws.send_text(json.dumps({"type": "context", "resume": "Built payment APIs at Acme.",
                                 "style": "star", "language": "Go", "ignored": "x"}))
        ws.send_bytes(b"\x00" * 3200)
        _collect(ws, 8)
    last = client.fake_llm.last
    assert "Built payment APIs at Acme." in last["system"]
    assert "Preferred language: Go." in last["system"]
    assert last["model"] == "claude-sonnet-5-5"


def test_manual_answer_now(make_client):
    client = make_client()
    with client.websocket_connect("/ws/stream?speaker=user&token=s3cret") as ws:
        ws.send_text(json.dumps({"type": "answer_now", "text": "Explain what a mutex is"}))
        msgs = _collect(ws, 5)
    assert msgs[-1]["type"] == "answer_done"
    assert client.fake_llm.last["model"] == "claude-haiku-5-5"


def test_session_stream_persists_and_retrieves_resume(make_client):
    client = make_client([SttEvent("Tell me about your Kafka experience?", True, True)])
    client.post("/documents", files={"file": ("cv.txt", b"Led a Kafka migration at Acme.\n\nLoves hiking.")})
    sid = client.post("/sessions", json={"role": "SWE", "company": "Acme"}).json()["id"]
    with client.websocket_connect(f"/ws/stream?speaker=interviewer&session_id={sid}&token=s3cret") as ws:
        ws.send_bytes(b"\x00" * 3200)
        _collect(ws, 8)
    assert "Led a Kafka migration" in client.fake_llm.last["system"]
    detail = client.get(f"/sessions/{sid}").json()
    assert detail["turns"][0]["text"].startswith("Tell me about your Kafka")
    assert detail["answers"][0]["text"] == "Sure. Here is a short answer."


def test_unknown_session_is_rejected(make_client):
    client = make_client()
    with client.websocket_connect("/ws/stream?session_id=999&token=s3cret") as ws:
        assert json.loads(ws.receive_text())["type"] == "error"


def test_billing_gate_blocks_after_free_sessions(make_client):
    client = make_client(free_sessions=1)
    s1 = client.post("/sessions", json={}).json()["id"]
    s2 = client.post("/sessions", json={}).json()["id"]
    with client.websocket_connect(f"/ws/stream?session_id={s1}&token=s3cret"):
        pass  # consumes the one free session
    with client.websocket_connect(f"/ws/stream?session_id={s2}&token=s3cret") as ws:
        msg = json.loads(ws.receive_text())
    assert msg["type"] == "error" and "credits" in msg["message"]
    assert client.get("/billing/status").json()["free_sessions_left"] == 0


def test_invented_claims_in_behavioral_answer_trigger_warning(make_client):
    from app.llm.fake import FakeLlm

    llm = FakeLlm(["At Globex I cut costs by 40% ", "and led 25 engineers."])
    client = make_client(llm=llm)
    with client.websocket_connect("/ws/stream?speaker=user&token=s3cret") as ws:
        ws.send_text(json.dumps({"type": "context", "resume": "Backend engineer at Acme. Built APIs."}))
        ws.send_text(json.dumps({"type": "answer_now", "text": "Tell me about a time you led a project"}))
        msgs = [json.loads(ws.receive_text()) for _ in range(5)]  # latency, 2 tokens, done, warning
    warn = next(m for m in msgs if m["type"] == "answer_warning")
    claims = warn["claims"]
    assert "40%" in claims and "Globex" in claims and any(c.startswith("25") for c in claims)


def test_supported_behavioral_answer_has_no_warning(make_client):
    from app.llm.fake import FakeLlm

    client = make_client(llm=FakeLlm(["I built APIs at Acme."]))
    with client.websocket_connect("/ws/stream?speaker=user&token=s3cret") as ws:
        ws.send_text(json.dumps({"type": "context", "resume": "Backend engineer at Acme. Built APIs."}))
        ws.send_text(json.dumps({"type": "answer_now", "text": "Tell me about a time you led a project"}))
        msgs = [json.loads(ws.receive_text()) for _ in range(3)]  # latency, token, done
        assert msgs[-1]["type"] == "answer_done"
        ws.send_text(json.dumps({"type": "answer_now", "text": "Explain what a mutex is"}))
        nxt = json.loads(ws.receive_text())
    assert nxt["type"] != "answer_warning"  # nothing was queued behind the first answer


def test_behavioral_answer_without_resume_says_it_is_invented(make_client):
    client = make_client()
    with client.websocket_connect("/ws/stream?speaker=user&token=s3cret") as ws:
        ws.send_text(json.dumps({"type": "answer_now", "text": "Tell me about a time you failed"}))
        msgs = [json.loads(ws.receive_text()) for _ in range(6)]
    warn = next(m for m in msgs if m["type"] == "answer_warning")
    assert "No résumé" in warn["note"]


def test_technical_answers_are_not_grounding_checked(make_client):
    from app.llm.fake import FakeLlm

    client = make_client(llm=FakeLlm(["A mutex guards 1 critical section; O(1) lock in 64 bits."]))
    with client.websocket_connect("/ws/stream?speaker=user&token=s3cret") as ws:
        ws.send_text(json.dumps({"type": "answer_now", "text": "Explain what a mutex is"}))
        msgs = [json.loads(ws.receive_text()) for _ in range(3)]
    assert all(m["type"] != "answer_warning" for m in msgs)
