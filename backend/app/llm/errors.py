"""Short, user-safe reasons for provider failures (never include keys or raw provider messages)."""
from __future__ import annotations

REASONS = {
    "auth": "The AI provider rejected the API key. Check the key in your .env file and restart the backend.",
    "rate_limit": "The AI provider's rate limit was reached (free tiers have low limits). Wait a minute and try again.",
    "not_found": "The AI model name was not found. Check the model settings in your .env file.",
    "blocked": "The AI provider declined to answer this request.",
    "server": "The AI provider had an error. Try again in a moment.",
    "timeout": "The AI model took too long to start answering. Try again, or pick a faster model in your .env file.",
    "cli_login": "Claude Code is not logged in. Open Terminal, run `claude` once and log in, then try again.",
    "cli_limit": "Your Claude subscription usage limit was reached. Wait for it to reset, or switch provider in .env.",
    "unsupported": "This provider can't do that (the Claude Code option is text-only; screenshots need the API providers).",
    "network": "Cannot reach the AI provider. Check your internet connection.",
    "empty": "The AI provider returned no answer. Try again.",
}


def reason_for_status(status: int) -> str:
    if status in (401, 403):
        return "auth"
    if status == 429:
        return "rate_limit"
    if status == 404:
        return "not_found"
    return "server"


def friendly(reason: str | None) -> str:
    return REASONS.get(reason or "", REASONS["empty"])


# Failures where trying the fast model can help (a bad key would fail the same way, so not "auth").
RETRYABLE = {"network", "timeout", "server", "rate_limit", "not_found", "empty"}
