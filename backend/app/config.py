from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    server_port: int = 8787
    app_secret: str = "dev-secret-change-me"

    # Speech-to-text
    stt_provider: str = "deepgram"  # deepgram | fake
    deepgram_api_key: str = ""
    deepgram_model: str = "nova-3"
    stt_language: str = "en"
    sample_rate: int = 16000
    # Silence (ms) before Deepgram marks an utterance finished
    endpointing_ms: int = 700

    # Privacy: audio is never stored
    store_audio: bool = False


def get_settings() -> Settings:
    return Settings()
