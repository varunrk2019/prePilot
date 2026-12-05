import asyncio
import json
import os
import stat
import sys
import time

import pytest

from app.config import ConfigError, Settings
from app.llm import make_llm
from app.llm.claude_cli_client import ClaudeCliLlm, classify_failure, parse_cli_line
from app.llm.errors import friendly

STUB = r'''#!{python}
import json, os, sys, time
mode = os.environ.get("STUB_MODE", "normal")
args = sys.argv[1:]
prompt = sys.stdin.read()
def emit(o): print(json.dumps(o), flush=True)
def delta(t): emit({{"type": "stream_event", "event": {{"type": "content_block_delta", "index": 0,
                    "delta": {{"type": "text_delta", "text": t}}}}}})
rec = os.environ.get("STUB_RECORD")
if rec:
    sp = args[args.index("--system-prompt-file") + 1]
    json.dump({{"args": args, "stdin": prompt, "system": open(sp).read(), "cwd": os.getcwd(),
               "has_key": "ANTHROPIC_API_KEY" in os.environ, "pid": os.getpid(),
               "sp_mode": oct(os.stat(sp).st_mode & 0o777)}}, open(rec, "w"))
emit({{"type": "system", "subtype": "init"}})
if mode == "normal":
    delta("Hello "); delta("world")
    emit({{"type": "result", "subtype": "success", "is_error": False, "result": "Hello world"}})
elif mode == "result_only":
    emit({{"type": "result", "subtype": "success", "is_error": False, "result": "Only final"}})
elif mode == "login":
    emit({{"type": "result", "subtype": "success", "is_error": True, "result": "Not logged in - Please run /login"}})
elif mode == "limit":
    emit({{"type": "rate_limit_event", "rate_limit_info": {{"status": "rejected"}}}})
    emit({{"type": "result", "subtype": "success", "is_error": True, "result": "You have hit your usage limit"}})
elif mode == "slow":
    time.sleep(30)
elif mode == "forever":
    while True:
        delta("word ")
elif mode == "garbage":
    print("not json", flush=True); print("[1, 2]", flush=True)
elif mode == "stderr_login":
    sys.stderr.write("Error: not authenticated. Please run /login"); sys.exit(1)
elif mode == "hang_after_text":
    delta("part"); time.sleep(30)
'''


@pytest.fixture
def stub(tmp_path, monkeypatch):
    path = tmp_path / "claude"
    path.write_text(STUB.format(python=sys.executable))
    path.chmod(path.stat().st_mode | stat.S_IEXEC)

    def use(mode: str, **kw) -> ClaudeCliLlm:
        monkeypatch.setenv("STUB_MODE", mode)
        return ClaudeCliLlm(cli_path=str(path), **kw)

    return use


def run(llm, **kw):
    async def go():
        return [t async for t in llm.stream(system="SYS TEXT", user="the question", model="haiku",
                                            max_tokens=100, **kw)]
    return asyncio.run(go())


def alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False


def test_streams_text_deltas(stub):
    llm = stub("normal")
    assert run(llm) == ["Hello ", "world"] and llm.last_error is None


def test_invocation_is_private_minimal_and_uses_the_subscription_login(stub, tmp_path, monkeypatch):
    rec = tmp_path / "rec.json"
    monkeypatch.setenv("STUB_RECORD", str(rec))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-should-not-be-passed")
    llm = stub("normal")
    run(llm)
    r = json.loads(rec.read_text())
    a = r["args"]
    assert "--bare" not in a                                    # --bare would ignore the subscription login
    assert a[a.index("--tools") + 1] == "" and "--no-session-persistence" in a
    assert a[a.index("--model") + 1] == "haiku" and "--strict-mcp-config" in a
    assert "the question" not in " ".join(a) and "SYS TEXT" not in " ".join(a)  # nothing sensitive in argv
    assert r["stdin"] == "the question" and r["system"] == "SYS TEXT"
    assert r["sp_mode"] == "0o600"
    assert r["has_key"] is False                                # API key stripped: no accidental API billing
    assert "preppilot-cli-" in r["cwd"] and not os.path.exists(r["cwd"])  # temp dir used, then cleaned up


def test_falls_back_to_the_final_result_when_nothing_was_streamed(stub):
    assert run(stub("result_only")) == ["Only final"]


def test_login_and_limit_problems_are_explained(stub):
    login = stub("login")
    assert run(login) == [] and login.last_error == "cli_login" and "log" in friendly("cli_login").lower()
    limit = stub("limit")
    assert run(limit) == [] and limit.last_error == "cli_limit"
    err = stub("stderr_login")
    assert run(err) == [] and err.last_error == "cli_login"


def test_garbage_output_is_ignored_and_reported_as_empty(stub):
    llm = stub("garbage")
    assert run(llm) == [] and llm.last_error == "empty"


def test_a_silent_model_times_out_and_the_process_is_killed(stub, tmp_path, monkeypatch):
    rec = tmp_path / "rec.json"
    monkeypatch.setenv("STUB_RECORD", str(rec))
    llm = stub("slow", timeout_s=1.0)
    t0 = time.perf_counter()
    assert run(llm) == [] and llm.last_error == "timeout"
    assert time.perf_counter() - t0 < 6
    assert not alive(json.loads(rec.read_text())["pid"])


def test_runaway_output_is_capped_and_killed(stub, tmp_path, monkeypatch):
    rec = tmp_path / "rec.json"
    monkeypatch.setenv("STUB_RECORD", str(rec))
    out = run(stub("forever"))
    assert 0 < len("".join(out)) < 20000          # max_tokens=100 -> cap, not an endless stream
    assert not alive(json.loads(rec.read_text())["pid"])


def test_cancelling_midway_kills_the_process(stub, tmp_path, monkeypatch):
    rec = tmp_path / "rec.json"
    monkeypatch.setenv("STUB_RECORD", str(rec))
    llm = stub("hang_after_text")

    async def go():
        agen = llm.stream(system="s", user="u", model="haiku", max_tokens=50)
        first = await agen.__anext__()
        await agen.aclose()          # what a cancelled answer does
        return first

    assert asyncio.run(go()) == "part"
    assert not alive(json.loads(rec.read_text())["pid"])


def test_images_bad_models_and_missing_binary(stub):
    llm = stub("normal")
    assert run(llm, image_b64="aGk=") == [] and llm.last_error == "unsupported"

    async def bad():
        return [t async for t in llm.stream(system="s", user="u", model="../x; rm", max_tokens=5)]

    assert asyncio.run(bad()) == [] and llm.last_error == "not_found"
    with pytest.raises(ConfigError, match="claude"):
        ClaudeCliLlm(cli_path="definitely-not-installed-claude")


def test_parser_and_classifier_edge_cases():
    assert parse_cli_line("garbage") == ("ignore", "")
    assert parse_cli_line("[1]") == ("ignore", "")
    thinking = {"type": "stream_event", "event": {"type": "content_block_delta",
                "delta": {"type": "thinking_delta", "thinking": "hmm"}}}
    assert parse_cli_line(json.dumps(thinking)) == ("ignore", "")
    ok = {"type": "rate_limit_event", "rate_limit_info": {"status": "allowed"}}
    assert parse_cli_line(json.dumps(ok)) == ("ignore", "")
    assert classify_failure("Please run /login") == "cli_login"
    assert classify_failure("You hit your usage limit") == "cli_limit"
    assert classify_failure("the model generated an overloaded response") == "server"  # 'rate' inside a word


def test_provider_selection_and_models(stub, tmp_path):
    s = Settings(_env_file=None, llm_provider="claude_cli", claude_cli_path=str(tmp_path / "claude"))
    stub("normal")  # creates the stub binary
    assert isinstance(make_llm(s), ClaudeCliLlm)
    assert (s.fast_model, s.strong_model) == ("haiku", "sonnet")


@pytest.mark.skipif(os.environ.get("PREPPILOT_REAL_CLI") != "1", reason="uses real subscription quota")
def test_real_claude_cli_end_to_end():
    llm = ClaudeCliLlm(timeout_s=60)

    async def go():
        return [t async for t in llm.stream(system="Answer with exactly one word.", user="Say: ok",
                                            model="haiku", max_tokens=20)]

    out = "".join(asyncio.run(go()))
    assert out.strip() and llm.last_error is None
