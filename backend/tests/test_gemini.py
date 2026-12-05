import asyncio
import json

import httpx
import pytest

from app.config import ConfigError, Settings
from app.llm import make_llm
from app.llm.anthropic_client import AnthropicLlm
from app.llm.errors import friendly, reason_for_status
from app.llm.fake import FakeLlm
from app.llm.gemini_client import GeminiLlm, parse_gemini_event


def sse(*events: dict) -> bytes:
    return "".join(f"data: {json.dumps(e)}\r\n\r\n" for e in events).encode()


def text_event(text: str, **extra) -> dict:
    return {"candidates": [{"content": {"parts": [{"text": text, **extra}]}}]}


def collect(llm, **kw) -> list[str]:
    async def run():
        return [t async for t in llm.stream(system="SYS", user="hello", model="gemini-3.8-flash",
                                            max_tokens=100, **kw)]
    return asyncio.run(run())


def llm_with(handler, **kw) -> GeminiLlm:
    return GeminiLlm(api_key="KEY123", transport=httpx.MockTransport(handler), **kw)


def test_request_shape_and_key_stays_out_of_the_url():
    seen = {}

    def handler(req: httpx.Request) -> httpx.Response:
        seen["url"], seen["headers"], seen["body"] = str(req.url), req.headers, json.loads(req.content)
        return httpx.Response(200, content=sse(text_event("ok")))

    assert collect(llm_with(handler)) == ["ok"]
    assert seen["url"] == ("https://generativelanguage.googleapis.com/v1beta/models/"
                           "gemini-3.8-flash:streamGenerateContent?alt=sse")
    assert "KEY123" not in seen["url"] and seen["headers"]["x-goog-api-key"] == "KEY123"
    body = seen["body"]
    assert body["systemInstruction"]["parts"][0]["text"] == "SYS"
    assert body["contents"] == [{"role": "user", "parts": [{"text": "hello"}]}]
    assert body["generationConfig"] == {"maxOutputTokens": 100}  # no thinking config unless asked


def test_thinking_level_is_sent_only_when_configured():
    seen = {}

    def handler(req):
        seen["body"] = json.loads(req.content)
        return httpx.Response(200, content=sse(text_event("ok")))

    collect(llm_with(handler, thinking_level="low"))
    assert seen["body"]["generationConfig"]["thinkingConfig"] == {"thinkingLevel": "low"}


def test_streams_chunks_in_order_and_skips_thought_parts():
    def handler(_req):
        return httpx.Response(200, content=sse(
            {"candidates": [{"content": {"parts": [{"text": "hidden reasoning", "thought": True}]}}]},
            text_event("Short "), text_event("answer."),
            {"usageMetadata": {"totalTokenCount": 5}},
        ) + b": keep-alive comment\r\n\r\n")

    assert collect(llm_with(handler)) == ["Short ", "answer."]


def test_image_is_sent_as_inline_data_before_the_text():
    seen = {}

    def handler(req):
        seen["parts"] = json.loads(req.content)["contents"][0]["parts"]
        return httpx.Response(200, content=sse(text_event("seen")))

    collect(llm_with(handler), image_b64="aGk=", image_media_type="image/jpeg")
    assert seen["parts"][0] == {"inlineData": {"mimeType": "image/jpeg", "data": "aGk="}}
    assert seen["parts"][1] == {"text": "hello"}


@pytest.mark.parametrize("status,reason", [(401, "auth"), (403, "auth"), (429, "rate_limit"),
                                           (404, "not_found"), (500, "server"), (503, "server")])
def test_http_errors_become_short_reasons_without_raising(status, reason):
    llm = llm_with(lambda _r: httpx.Response(status, json={"error": {"message": "secret detail"}}))
    assert collect(llm) == []
    assert llm.last_error == reason
    assert reason_for_status(status) == reason
    assert "secret detail" not in friendly(llm.last_error)


def test_network_failure_is_reported_not_raised():
    def handler(_req):
        raise httpx.ConnectError("boom")

    llm = llm_with(handler)
    assert collect(llm) == [] and llm.last_error == "network"


def test_blocked_and_empty_replies():
    blocked = llm_with(lambda _r: httpx.Response(200, content=sse({"promptFeedback": {"blockReason": "SAFETY"}})))
    assert collect(blocked) == [] and blocked.last_error == "blocked"
    empty = llm_with(lambda _r: httpx.Response(200, content=b""))
    assert collect(empty) == [] and empty.last_error == "empty"


def test_last_error_resets_on_the_next_successful_call():
    replies = iter([httpx.Response(429), httpx.Response(200, content=sse(text_event("fine")))])
    llm = llm_with(lambda _r: next(replies))
    assert collect(llm) == [] and llm.last_error == "rate_limit"
    assert collect(llm) == ["fine"] and llm.last_error is None


def test_model_name_is_validated_before_any_request():
    called = []
    llm = llm_with(lambda r: called.append(r) or httpx.Response(200))

    async def run():
        return [t async for t in llm.stream(system="s", user="u", model="../evil?x=1", max_tokens=5)]

    assert asyncio.run(run()) == [] and llm.last_error == "not_found" and called == []


def test_parse_event_edge_cases():
    assert parse_gemini_event("not json") == (None, None)
    assert parse_gemini_event("[1]") == (None, None)
    assert parse_gemini_event(json.dumps({"candidates": []})) == (None, None)
    assert parse_gemini_event(json.dumps(text_event("x"))) == ("x", None)
    safety = {"candidates": [{"content": {"parts": []}, "finishReason": "SAFETY"}]}
    assert parse_gemini_event(json.dumps(safety)) == (None, "blocked")


def test_missing_key_is_a_clear_config_error():
    with pytest.raises(ConfigError, match="GEMINI_API_KEY"):
        GeminiLlm(api_key="")


def test_provider_selection_and_model_routing():
    g = Settings(_env_file=None, llm_provider="gemini", gemini_api_key="k")
    assert isinstance(make_llm(g), GeminiLlm)
    assert (g.fast_model, g.strong_model) == ("gemini-3.5-flash-lite", "gemini-3.8-flash")
    a = Settings(_env_file=None, llm_provider="anthropic", anthropic_api_key="k")
    assert isinstance(make_llm(a), AnthropicLlm)
    assert (a.fast_model, a.strong_model) == ("claude-haiku-5-5", "claude-sonnet-5-5")
    custom = Settings(_env_file=None, llm_provider="gemini", gemini_model_fast="m1", gemini_model_strong="m2")
    assert (custom.fast_model, custom.strong_model) == ("m1", "m2")


def test_anthropic_client_also_reports_reasons():
    llm = AnthropicLlm(api_key="k", transport=httpx.MockTransport(lambda _r: httpx.Response(429)))
    assert collect(llm) == [] and llm.last_error == "rate_limit"


# ------------------------------------------------------------ the user sees the reason
class FailingLlm(FakeLlm):
    def __init__(self, reason: str) -> None:
        super().__init__()
        self.last_error = reason

    async def stream(self, **_kw):  # type: ignore[override]
        if False:
            yield ""


def test_stream_shows_the_reason_when_the_provider_fails(make_client):
    client = make_client(llm=FailingLlm("rate_limit"))
    with client.websocket_connect("/ws/stream?speaker=user&token=s3cret") as ws:
        ws.send_text(json.dumps({"type": "answer_now", "text": "Explain a mutex"}))
        msgs = []
        while True:
            m = json.loads(ws.receive_text())
            msgs.append(m)
            if m["type"] == "answer_done":
                break
    err = next(m for m in msgs if m["type"] == "error")
    assert "rate limit" in err["message"].lower()


def test_rest_routes_return_the_reason_on_provider_failure(make_client):
    client = make_client(llm=FailingLlm("auth"))
    r = client.post("/mock/question", json={"role": "SWE"})
    assert r.status_code == 502 and "rejected the API key" in r.json()["detail"]
    sid = client.post("/sessions", json={}).json()["id"]
    client.post("/documents", files={"file": ("cv.txt", b"Some resume text here.")})
    assert "rejected" in client.post("/resume/deep-dive", json={}).json()["detail"]
    assert sid


@pytest.mark.parametrize("question,model", [
    ("What is the difference between LangChain and LangGraph?", "gemini-3.8-flash"),  # ai -> strong
    ("Explain what a mutex is", "gemini-3.5-flash-lite"),                              # technical -> fast
])
def test_gemini_models_are_used_for_routing_when_selected(make_client, question, model):
    client = make_client(llm=FakeLlm(["ok"]), llm_provider="gemini", gemini_api_key="k")
    with client.websocket_connect("/ws/stream?speaker=user&token=s3cret") as ws:
        ws.send_text(json.dumps({"type": "answer_now", "text": question}))
        while json.loads(ws.receive_text())["type"] != "answer_done":
            pass
    assert client.fake_llm.last["model"] == model


def test_a_silent_model_is_reported_as_a_timeout_not_a_network_error():
    def handler(_req):
        raise httpx.ReadTimeout("no bytes")

    llm = llm_with(handler)
    assert collect(llm) == [] and llm.last_error == "timeout"
    assert "too long" in friendly("timeout")
    a = AnthropicLlm(api_key="k", transport=httpx.MockTransport(handler))
    assert collect(a) == [] and a.last_error == "timeout"
