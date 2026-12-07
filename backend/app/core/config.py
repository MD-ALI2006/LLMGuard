from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = BASE_DIR / "data"


class Settings(BaseSettings):
    """Centralized application settings loaded from environment variables."""

    app_name: str = "LLMGuard API"
    app_version: str = "0.2.0"
    environment: str = "development"
    debug: bool = True

    api_host: str = "127.0.0.1"
    api_port: int = 8000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    database_url: str = f"sqlite:///{(DATA_DIR / 'llmguard.db').as_posix()}"

    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"

    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    langfuse_base_url: str = "https://cloud.langfuse.com"
    langfuse_host: str = ""

    deepeval_faithfulness_threshold: float = 0.7
    deepeval_relevance_threshold: float = 0.7
    deepeval_hallucination_threshold: float = 0.3
    guardrails_fail_closed: bool = True

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def effective_langfuse_base_url(self) -> str:
        base = self.langfuse_base_url.strip() or self.langfuse_host.strip()
        return (base or "https://cloud.langfuse.com").rstrip("/")

    @property
    def is_gemini_configured(self) -> bool:
        return bool(self.gemini_api_key.strip())

    @property
    def is_langfuse_configured(self) -> bool:
        return bool(self.langfuse_public_key.strip() and self.langfuse_secret_key.strip())


settings = Settings()
