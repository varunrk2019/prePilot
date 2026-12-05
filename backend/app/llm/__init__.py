from app.config import Settings
from app.llm.anthropic_client import AnthropicLlm
from app.llm.base import LlmClient
from app.llm.claude_cli_client import ClaudeCliLlm
from app.llm.fake import FakeLlm
from app.llm.gemini_client import GeminiLlm

__all__ = ["LlmClient", "make_llm"]


def make_llm(settings: Settings) -> LlmClient:
    if settings.llm_provider == "fake":
        return FakeLlm()
    if settings.llm_provider == "claude_cli":
        return ClaudeCliLlm(cli_path=settings.claude_cli_path, timeout_s=settings.llm_timeout_s)
    if settings.llm_provider == "gemini":
        return GeminiLlm(api_key=settings.gemini_api_key, thinking_level=settings.gemini_thinking_level,
                         timeout_s=settings.llm_timeout_s)
    return AnthropicLlm(api_key=settings.anthropic_api_key, timeout_s=settings.llm_timeout_s)
