import importlib.util
import json
import pathlib

from app.llm.fake import FakeLlm


class FlakyStrong(FakeLlm):
    """Fails on the strong model with a chosen reason; answers normally on the fast model."""

    def __init__(self, reason: str, strong: str = "claude-sonnet-5-5") -> None:
        super().__init__(["Fast ", "answer."])
        self.reason, self.strong = reason, strong
        self.calls: list[str] = []
        self.last_error: str | None = None

    async def stream(self, *, system, user, model, max_tokens, **_kw):  # type: ignore[override]
        self.calls.append(model)
        self.last_error = None
        if model == self.strong:
            self.last_error = self.reason
            return
        for t in self.tokens or []:
            yield t


def _ask(client, question):
    msgs = []
    with client.websocket_connect("/ws/stream?speaker=user&token=s3cret") as ws:
        ws.send_text(json.dumps({"type": "answer_now", "text": question}))
        while True:
            m = json.loads(ws.receive_text())
            msgs.append(m)
            if m["type"] == "answer_done":
                return msgs


AI_Q = "What is the difference between LangChain and LangGraph?"  # routed to the strong model


def test_a_failing_strong_model_falls_back_to_the_fast_model(make_client):
    llm = FlakyStrong("network")
    msgs = _ask(make_client(llm=llm), AI_Q)
    assert llm.calls == ["claude-sonnet-5-5", "claude-haiku-5-5"]
    assert "".join(m["text"] for m in msgs if m["type"] == "answer_token") == "Fast answer."
    assert not any(m["type"] == "error" for m in msgs)


def test_rate_limits_and_server_errors_also_fall_back(make_client):
    for reason in ("timeout", "rate_limit", "server", "not_found", "empty"):
        llm = FlakyStrong(reason)
        msgs = _ask(make_client(llm=llm), AI_Q)
        assert llm.calls[-1] == "claude-haiku-5-5", reason
        assert any(m["type"] == "answer_token" for m in msgs), reason


def test_bad_key_is_not_retried_and_is_explained(make_client):
    llm = FlakyStrong("auth")
    msgs = _ask(make_client(llm=llm), AI_Q)
    assert llm.calls == ["claude-sonnet-5-5"]  # the fast model would fail the same way
    err = next(m for m in msgs if m["type"] == "error")
    assert "rejected the API key" in err["message"]


def test_fast_model_questions_are_not_retried(make_client):
    llm = FlakyStrong("network", strong="claude-haiku-5-5")
    msgs = _ask(make_client(llm=llm), "Explain what a mutex is")  # technical -> fast model
    assert llm.calls == ["claude-haiku-5-5"]
    assert any(m["type"] == "error" for m in msgs)


def test_both_models_failing_shows_one_clear_error(make_client):
    class Dead(FlakyStrong):
        async def stream(self, *, system, user, model, max_tokens, **_kw):  # type: ignore[override]
            self.calls.append(model)
            self.last_error = "rate_limit"
            return
            yield ""

    llm = Dead("rate_limit")
    msgs = _ask(make_client(llm=llm), AI_Q)
    assert llm.calls == ["claude-sonnet-5-5", "claude-haiku-5-5"]
    errors = [m for m in msgs if m["type"] == "error"]
    assert len(errors) == 1 and "rate limit" in errors[0]["message"].lower()


def test_real_e2e_error_snippets_are_short_and_free_of_the_key():
    spec = importlib.util.spec_from_file_location(
        "real_e2e", pathlib.Path(__file__).resolve().parent.parent / "scripts" / "real_e2e.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod._snippet(b'{"err_msg": "Invalid credentials", "err_code": "INVALID_AUTH"}') == "Invalid credentials"
    assert mod._snippet(b'{"error": {"message": "API key not valid"}}') == "API key not valid"
    assert len(mod._snippet(b"x" * 1000)) == 160 and mod._snippet(None) == ""
