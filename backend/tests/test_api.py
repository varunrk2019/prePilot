import io

import docx
import pytest

from app.llm.fake import FakeLlm
from app.rag.chunk import chunk_text
from app.rag.parse import DocumentError, parse_document
from app.rag.retrieve import bm25_rank


def test_auth_required(make_client):
    client = make_client()
    client.headers.pop("Authorization")
    assert client.get("/sessions").status_code == 401
    client.headers["Authorization"] = "Bearer wrong"
    assert client.get("/sessions").status_code == 401


def test_session_crud_and_delete_cascades(make_client):
    client = make_client()
    s = client.post("/sessions", json={"company": "Acme", "role": "SWE", "kind": "interview"})
    assert s.status_code == 201
    sid = s.json()["id"]
    client.post(f"/sessions/{sid}/documents", files={"file": ("jd.txt", b"We need Python devs")})
    assert [x["id"] for x in client.get("/sessions").json()] == [sid]
    assert client.get(f"/sessions/{sid}").json()["company"] == "Acme"
    assert client.delete(f"/sessions/{sid}").status_code == 204
    assert client.get(f"/sessions/{sid}").status_code == 404
    assert client.get("/documents").json() == []  # session docs removed too


def test_invalid_session_kind_rejected(make_client):
    assert make_client().post("/sessions", json={"kind": "party"}).status_code == 422


def test_document_upload_txt_docx_and_errors(make_client):
    client = make_client()
    r = client.post("/documents", files={"file": ("cv.md", b"# Varun\nPython engineer")})
    assert r.status_code == 201 and r.json()["chars"] > 5
    buf = io.BytesIO()
    d = docx.Document()
    d.add_paragraph("Senior engineer at Acme")
    d.save(buf)
    assert client.post("/documents", files={"file": ("cv.docx", buf.getvalue())}).status_code == 201
    assert client.post("/documents", files={"file": ("cv.exe", b"x")}).status_code == 400
    assert client.post("/documents", files={"file": ("empty.txt", b"   ")}).status_code == 400
    bad = client.post("/documents", files={"file": ("cv.pdf", b"not a pdf")})
    assert bad.status_code == 400
    doc_id = client.get("/documents").json()[0]["id"]
    assert client.delete(f"/documents/{doc_id}").status_code == 204
    assert client.delete(f"/documents/{doc_id}").status_code == 404


def test_parse_limits():
    with pytest.raises(DocumentError):
        parse_document("a.txt", b"x" * (5 * 1024 * 1024 + 1))


def test_chunking_and_bm25():
    text = "\n\n".join(f"Paragraph {i} " + "word " * 80 for i in range(6))
    chunks = chunk_text(text, target=300, overlap=50)
    assert len(chunks) > 1 and all(c.strip() for c in chunks)
    docs = ["Led a Kafka streaming migration", "Enjoys hiking and photography",
            "Built React dashboards"]
    assert bm25_rank("Tell me about your Kafka experience", docs, k=1) == [0]
    assert bm25_rank("quantum", docs) == []


def test_summary_requires_transcript_then_stores(make_client):
    from app.stt.base import SttEvent

    client = make_client([SttEvent("Why do you want this role?", True, True)])
    sid = client.post("/sessions", json={}).json()["id"]
    assert client.post(f"/sessions/{sid}/summary").status_code == 400
    with client.websocket_connect(f"/ws/stream?session_id={sid}&token=s3cret") as ws:
        ws.send_bytes(b"\x00" * 3200)
        for _ in range(8):
            ws.receive_text()
    client.fake_llm.tokens = ["Great ", "summary."]
    assert client.post(f"/sessions/{sid}/summary").json() == {"summary": "Great summary."}
    assert client.get(f"/sessions/{sid}").json()["summary"] == "Great summary."
    assert client.delete(f"/sessions/{sid}/transcript").status_code == 204
    assert client.get(f"/sessions/{sid}").json()["turns"] == []


def test_billing_grant_disabled_by_default_and_enabled_in_dev(make_client):
    assert make_client().post("/billing/grant", json={"minutes": 5}).status_code == 403
    client = make_client(dev_credit_grants=True)
    assert client.post("/billing/grant", json={"minutes": 5}).json()["balance_minutes"] == 5.0
    assert client.get("/billing/status").json()["balance_minutes"] == 5.0


def test_mock_question_and_score(make_client):
    client = make_client(llm=FakeLlm(["Describe a time you led a project."]))
    q = client.post("/mock/question", json={"role": "SWE", "previous": ["Why us?"]})
    assert q.json()["question"] == "Describe a time you led a project."
    assert "Why us?" in client.fake_llm.last["user"]
    client.fake_llm.tokens = ['```json\n{"structure": 4, "relevance": 9, "clarity": "x", ',
                              '"tips": ["Add numbers", "Be brief", "c", "d"]}\n```']
    sc = client.post("/mock/score", json={"question": "Q?", "answer": "A."}).json()
    assert sc == {"structure": 4, "relevance": 5, "clarity": 1, "tips": ["Add numbers", "Be brief", "c"]}


def test_mock_followup(make_client):
    client = make_client(llm=FakeLlm(["What happened when the cache went stale?\nExtra line"]))
    r = client.post("/mock/followup", json={"question": "Tell me about caching.", "answer": "I used Redis."})
    assert r.json() == {"question": "What happened when the cache went stale?"}
    assert "I used Redis." in client.fake_llm.last["user"]


def test_mock_followup_failure_is_502(make_client):
    client = make_client(llm=FakeLlm([""]))
    assert client.post("/mock/followup", json={"question": "Q", "answer": "A"}).status_code == 502


def test_mock_score_bad_output_is_502(make_client):
    client = make_client(llm=FakeLlm(["no json here"]))
    assert client.post("/mock/score", json={"question": "Q", "answer": "A"}).status_code == 502


def test_mock_validation(make_client):
    client = make_client()
    assert client.post("/mock/question", json={"difficulty": "insane"}).status_code == 422


def test_vision_answer(make_client):
    client = make_client(llm=FakeLlm(["Use a hash map."]))
    ok = client.post("/vision/answer", json={"image_b64": "aGVsbG8=", "language": "Go"})
    assert ok.json() == {"text": "Use a hash map."}
    assert client.fake_llm.last["has_image"] is True
    assert client.fake_llm.last["model"] == "claude-sonnet-5-5"
    bad = client.post("/vision/answer", json={"image_b64": "***not base64***"})
    assert bad.status_code == 400
    wrong = client.post("/vision/answer", json={"image_b64": "aGVsbG8=", "media_type": "image/gif"})
    assert wrong.status_code == 422


def test_cors_allows_local_ui_only(make_client):
    client = make_client()
    ok = client.options("/sessions", headers={
        "Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "authorization,content-type"})
    assert ok.status_code == 200
    assert ok.headers["access-control-allow-origin"] == "http://localhost:5173"
    file_origin = client.options("/sessions", headers={
        "Origin": "null", "Access-Control-Request-Method": "GET"})
    assert file_origin.headers["access-control-allow-origin"] == "null"
    evil = client.options("/sessions", headers={
        "Origin": "https://evil.example", "Access-Control-Request-Method": "GET"})
    assert "access-control-allow-origin" not in evil.headers


def test_postgres_database_url_gives_a_clear_error():
    import pytest
    from pydantic import ValidationError

    from app.config import Settings

    with pytest.raises(ValidationError, match="sqlite:///./preppilot.db"):
        Settings(_env_file=None, database_url="postgres://u:p@localhost:5432/db")
    assert Settings(_env_file=None, database_url="sqlite:///./x.db").database_url == "sqlite:///./x.db"


def _real_provider_client(tmp_path, **overrides):
    from fastapi.testclient import TestClient

    from app.config import Settings
    from app.main import create_app

    cfg = Settings(_env_file=None, app_secret="s3cret", database_url=f"sqlite:///{tmp_path / 'c.db'}",
                   **overrides)
    client = TestClient(create_app(cfg))
    client.headers.update({"Authorization": "Bearer s3cret"})
    return client


def test_missing_deepgram_key_is_reported_over_the_socket(tmp_path):
    import json

    client = _real_provider_client(tmp_path, stt_provider="deepgram", deepgram_api_key="",
                                   llm_provider="fake")
    with client.websocket_connect("/ws/stream?token=s3cret") as ws:
        msg = json.loads(ws.receive_text())
    assert msg["type"] == "error" and "DEEPGRAM_API_KEY" in msg["message"]
    assert "STT_PROVIDER=fake" in msg["message"]
    client.app.state.db.dispose()


def test_missing_anthropic_key_is_reported_over_the_socket(tmp_path):
    import json

    client = _real_provider_client(tmp_path, stt_provider="fake", llm_provider="anthropic",
                                   anthropic_api_key="")
    with client.websocket_connect("/ws/stream?token=s3cret") as ws:
        msg = json.loads(ws.receive_text())
    assert msg["type"] == "error" and "ANTHROPIC_API_KEY" in msg["message"]
    client.app.state.db.dispose()


def test_missing_anthropic_key_gives_a_clear_http_error(tmp_path):
    client = _real_provider_client(tmp_path, stt_provider="fake", llm_provider="anthropic",
                                   anthropic_api_key="")
    r = client.post("/mock/question", json={"role": "SWE"})
    assert r.status_code == 503 and "ANTHROPIC_API_KEY" in r.json()["detail"]
    client.app.state.db.dispose()


def test_public_server_refuses_weak_secret():
    import pytest

    from app.config import ConfigError, Settings
    from app.main import create_app

    for secret in ("dev-secret-change-me", "short"):
        with pytest.raises(ConfigError):
            create_app(Settings(_env_file=None, public_server=True, app_secret=secret, stt_provider="fake",
                                llm_provider="fake", database_url="sqlite://"))
    ok = create_app(Settings(_env_file=None, public_server=True, app_secret="x" * 32, stt_provider="fake",
                             llm_provider="fake", database_url="sqlite://"))
    ok.state.db.dispose()
