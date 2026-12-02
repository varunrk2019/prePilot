from app.config import Settings
from app.stt.base import SttEvent, SttProvider
from app.stt.deepgram import DeepgramStt
from app.stt.fake import FakeStt

__all__ = ["SttEvent", "SttProvider", "make_stt"]


def make_stt(settings: Settings) -> SttProvider:
    if settings.stt_provider == "fake":
        return FakeStt.demo()
    return DeepgramStt(
        api_key=settings.deepgram_api_key,
        model=settings.deepgram_model,
        language=settings.stt_language,
        sample_rate=settings.sample_rate,
        endpointing_ms=settings.endpointing_ms,
    )


_ = (DeepgramStt, FakeStt)
