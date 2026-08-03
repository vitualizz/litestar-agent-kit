"""Application settings, bound from environment variables and an optional .env.

Env var names are the field names uppercased (for example `AUTH_ENABLED`,
`OPENAI_API_KEY`, `LANGFUSE_BASE_URL`). Note the tracing host is `LANGFUSE_BASE_URL`,
deliberately not the SDK's `LANGFUSE_HOST`, to keep this app's config surface
self-describing.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    auth_enabled: bool = True
    api_key: str | None = None

    llm_model: str = "gpt-4o-mini"
    openai_api_key: str | None = None
    use_fake_llm: bool = False

    langfuse_public_key: str | None = None
    langfuse_secret_key: str | None = None
    langfuse_base_url: str | None = None

    session_max_entries: int = 1000

    rate_limit_max_requests: int = 30
    rate_limit_window_seconds: float = 60.0

    workers: int = 1
    host: str = "127.0.0.1"
    port: int = 8000

    @property
    def langfuse_configured(self) -> bool:
        return bool(
            self.langfuse_public_key
            and self.langfuse_secret_key
            and self.langfuse_base_url
        )
