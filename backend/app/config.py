from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class ConfigError(ValueError):
    """A required setting (for example an API key) is missing. The message is safe to show users."""


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")

    server_port: int = 8787
    app_secret: str = "dev-secret-change-me"
    # Set PUBLIC_SERVER=true when the server is reachable from the internet (a cloud host): it then
    # refuses to start with the default or a short APP_SECRET.
    public_server: bool = False

    # Speech-to-text
    stt_provider: str = "deepgram"  # deepgram | fake
    deepgram_api_key: str = ""
    deepgram_model: str = "nova-3"
    stt_language: str = "en"
    sample_rate: int = 16000
    # Silence (ms) before Deepgram marks an utterance finished
    endpointing_ms: int = 700

    # LLM
    llm_provider: str = "anthropic"  # anthropic | gemini | claude_cli | fake
    anthropic_api_key: str = ""
    llm_model_fast: str = "claude-haiku-5-5"
    llm_model_strong: str = "claude-sonnet-5-5"
    llm_max_tokens: int = 600
    # Give up on a silent model after this many seconds (then the fast model is tried).
    llm_timeout_s: float = 12.0

    # Claude Code CLI (`claude -p`) on a Claude subscription: no API key, slower, shares your usage limits
    claude_cli_path: str = "claude"
    claude_cli_model_fast: str = "haiku"
    claude_cli_model_strong: str = "sonnet"

    # Google Gemini (free tier available; free-tier prompts may be used by Google to improve products)
    gemini_api_key: str = ""
    gemini_model_fast: str = "gemini-3.5-flash-lite"
    gemini_model_strong: str = "gemini-3.8-flash"
    gemini_thinking_level: str = ""  # optional (e.g. "low"); empty = provider default

    # Persistence (SQLite by default; any SQLAlchemy URL works)
    database_url: str = "sqlite:///./preppilot.db"

    @property
    def fast_model(self) -> str:
        if self.llm_provider == "gemini":
            return self.gemini_model_fast
        if self.llm_provider == "claude_cli":
            return self.claude_cli_model_fast
        return self.llm_model_fast

    @property
    def strong_model(self) -> str:
        if self.llm_provider == "gemini":
            return self.gemini_model_strong
        if self.llm_provider == "claude_cli":
            return self.claude_cli_model_strong
        return self.llm_model_strong

    def check_public_secret(self) -> None:
        if self.public_server and (self.app_secret == "dev-secret-change-me" or len(self.app_secret) < 24):
            raise ConfigError("PUBLIC_SERVER is on, so APP_SECRET must be at least 24 random characters "
                              "(not the default). Generate one with: openssl rand -hex 24")

    @field_validator("database_url")
    @classmethod
    def _supported_database(cls, v: str) -> str:
        if v.startswith(("postgres://", "postgresql://")):
            raise ValueError(
                "DATABASE_URL points at Postgres, which this build does not set up. "
                "Use DATABASE_URL=sqlite:///./preppilot.db in your .env file."
            )
        return v

    # Billing: first N sessions free, then per-second credits
    free_sessions: int = 10
    dev_credit_grants: bool = False  # enables POST /billing/grant (testing only)

    # Privacy: audio is never stored
    store_audio: bool = False


def get_settings() -> Settings:
    return Settings()
