from app.config import Settings
from app.llm.anthropic_client import AnthropicLlm
from app.llm.base import LlmClient
from app.llm.fake import FakeLlm

__all__ = ["LlmClient", "make_llm"]


def make_llm(settings: Settings) -> LlmClient:
    if settings.llm_provider == "fake":
        return FakeLlm()
    return AnthropicLlm(api_key=settings.anthropic_api_key)
