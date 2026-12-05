"""Claude Code CLI provider: answers via `claude -p` on a Claude subscription (no API key).

Trade-offs: every answer starts a process (slower than the API), and calls spend the same usage
limits as the rest of your Claude use. Text only. Never raises: it sets `last_error` and ends the
stream. The prompt goes in through stdin and the system prompt through a private temp file, so
résumé text never appears in the process list. `--bare` is deliberately NOT used: it ignores the
subscription login.
"""
from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import os
import re
import shutil
import tempfile
from collections.abc import AsyncIterator
from pathlib import Path

from app.config import ConfigError

log = logging.getLogger("preppilot.llm")
_MODEL_OK = re.compile(r"^[A-Za-z0-9._\[\]-]{1,80}$")
_LOGIN = re.compile(r"not logged in|/login|log in|login|authenticat|oauth|api key|unauthor", re.I)
_LIMIT = re.compile(r"\b(limits?|quota|usage|credits?)\b", re.I)


def classify_failure(text: str) -> str:
    """Map the tool's own error text to a short reason (the text itself is never shown or logged)."""
    if _LOGIN.search(text):
        return "cli_login"
    if _LIMIT.search(text):
        return "cli_limit"
    return "server"


def parse_cli_line(line: str) -> tuple[str, str]:
    """One stdout line -> (kind, payload). kinds: text | result | error | limit | ignore."""
    try:
        obj = json.loads(line)
    except json.JSONDecodeError:
        return "ignore", ""
    if not isinstance(obj, dict):
        return "ignore", ""
    kind = obj.get("type")
    if kind == "stream_event":
        ev = obj.get("event") or {}
        delta = ev.get("delta") or {}
        if ev.get("type") == "content_block_delta" and delta.get("type") == "text_delta":
            return "text", str(delta.get("text", ""))
        return "ignore", ""
    if kind == "rate_limit_event":
        status = (obj.get("rate_limit_info") or {}).get("status", "allowed")
        return ("limit", "") if status != "allowed" else ("ignore", "")
    if kind == "result":
        text = str(obj.get("result") or "")
        if obj.get("is_error") or obj.get("subtype") not in (None, "success"):
            return "error", text
        return "result", text
    return "ignore", ""


class ClaudeCliLlm:
    def __init__(self, cli_path: str = "claude", timeout_s: float = 12.0, max_parallel: int = 2) -> None:
        resolved = shutil.which(cli_path)
        if not resolved:
            raise ConfigError(
                "The Claude Code option needs the `claude` command: install Claude Code and log in "
                "(run `claude` once in Terminal), or choose another provider in .env, then restart."
            )
        self._cli = resolved
        self._timeout = timeout_s
        self._slots = asyncio.Semaphore(max_parallel)
        self.last_error: str | None = None

    async def stream(  # type: ignore[override]
        self,
        *,
        system: str,
        user: str,
        model: str,
        max_tokens: int,
        image_b64: str | None = None,
        image_media_type: str = "image/png",
    ) -> AsyncIterator[str]:
        self.last_error = None
        if image_b64:
            self.last_error = "unsupported"
            return
        if not _MODEL_OK.match(model):
            self.last_error = "not_found"
            return
        async with self._slots:
            async for tok in self._run(system, user, model, max_tokens):
                yield tok

    async def _run(self, system: str, user: str, model: str, max_tokens: int) -> AsyncIterator[str]:
        workdir = Path(tempfile.mkdtemp(prefix="preppilot-cli-"))
        sys_file = workdir / "system.txt"
        sys_file.write_text(system, encoding="utf-8")
        sys_file.chmod(0o600)
        # Use the subscription login, not an API key that happens to be in the environment.
        env = {k: v for k, v in os.environ.items() if k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")}
        args = [
            "-p", "--output-format", "stream-json", "--verbose", "--include-partial-messages",
            "--model", model, "--tools", "", "--no-session-persistence", "--setting-sources", "",
            "--strict-mcp-config", "--disable-slash-commands", "--system-prompt-file", str(sys_file),
        ]
        proc: asyncio.subprocess.Process | None = None
        got_text = False
        limited = False
        char_cap = max(2000, max_tokens * 8)
        sent = 0
        try:
            proc = await asyncio.create_subprocess_exec(
                self._cli, *args, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE, cwd=str(workdir), env=env, limit=4 * 1024 * 1024,
            )
            assert proc.stdin is not None and proc.stdout is not None and proc.stderr is not None
            stderr_task = asyncio.create_task(proc.stderr.read(4096))
            proc.stdin.write(user.encode("utf-8"))
            await proc.stdin.drain()
            proc.stdin.close()
            loop = asyncio.get_running_loop()
            deadline = loop.time() + self._timeout  # time allowed until the first word
            while True:
                wait = max(0.1, deadline - loop.time()) if not got_text else 60.0
                try:
                    raw = await asyncio.wait_for(proc.stdout.readline(), timeout=wait)
                except TimeoutError:
                    self.last_error = "timeout"
                    return
                if not raw:
                    break
                kind, payload = parse_cli_line(raw.decode("utf-8", "replace"))
                if kind == "text" and payload:
                    got_text = True
                    sent += len(payload)
                    yield payload
                    if sent >= char_cap:  # the CLI has no max-token flag: stop reading instead
                        return
                elif kind == "limit":
                    limited = True
                elif kind == "result" and not got_text and payload:
                    got_text = True
                    yield payload
                elif kind == "error":
                    self.last_error = classify_failure(payload + " " + ("limit" if limited else ""))
                    return
            await proc.wait()
            if not got_text:
                err = (await stderr_task).decode("utf-8", "replace") if not stderr_task.cancelled() else ""
                self.last_error = "cli_limit" if limited else (classify_failure(err) if err.strip() else "empty")
        except FileNotFoundError:
            self.last_error = "cli_login"
        except Exception as exc:  # noqa: BLE001 - never leak provider errors/secrets
            log.error("claude cli failed: %s", type(exc).__name__)
            self.last_error = "network"
        finally:
            if proc is not None and proc.returncode is None:
                with contextlib.suppress(ProcessLookupError):
                    proc.kill()
                with contextlib.suppress(Exception):
                    await asyncio.wait_for(proc.wait(), timeout=5)
            shutil.rmtree(workdir, ignore_errors=True)
