"""Environment-based backend configuration."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded strictly from environment variables / .env."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_env: Literal["development", "test", "staging", "production"] = "development"
    app_host: str = "0.0.0.0"
    app_port: int = Field(default=8000, ge=1, le=65535)
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    # CORS — comma-separated list of explicit allowed browser origins (never wildcard)
    cors_allowed_origins: str = "http://localhost:5173"

    # Database (no hardcoded connection strings or credentials)
    database_url: str | None = None
    db_pool_size: int = Field(default=5, ge=1, le=50)
    db_max_overflow: int = Field(default=10, ge=0, le=100)
    db_pool_timeout_seconds: float = Field(default=10.0, gt=0)
    db_connect_timeout_seconds: float = Field(default=5.0, gt=0)
    db_echo: bool = False

    # LLM & Embeddings (all credentials from env only — never hardcoded)
    llm_provider: Literal["gemini"] = "gemini"
    gemini_api_key: str | None = None
    gemini_api_base_url: str = "https://generativelanguage.googleapis.com/v1beta"
    llm_model: str = "gemini-3.5-flash-lite"
    llm_timeout_seconds: float = Field(default=45.0, gt=0, le=180)
    embedding_provider: Literal["gemini"] = "gemini"
    embedding_model: str = "gemini-embedding-001"
    embedding_dimension: int = Field(default=768, ge=1, le=4096)

    # Search providers (credentials from env only — never hardcoded)
    arxiv_api_base_url: str = "https://export.arxiv.org/api/query"
    openalex_api_base_url: str = "https://api.openalex.org"
    openalex_mailto: str | None = None
    semantic_scholar_api_url: str = "https://api.semanticscholar.org/graph/v1"
    semantic_scholar_api_key: str | None = None
    web_search_provider: Literal["tavily"] = "tavily"
    tavily_api_key: str | None = None
    tavily_api_url: str = "https://api.tavily.com/search"
    search_retry_attempts: int = Field(default=2, ge=0, le=5)
    search_max_queries_per_sub_question: int = Field(default=3, ge=1, le=6)

    # Bounded workflow & HTTP safety limits (consumed by later phases)
    max_sources_per_sub_question: int = Field(default=10, ge=1, le=50)
    max_sources_per_session: int = Field(default=30, ge=1, le=200)
    max_gap_search_rounds: int = Field(default=2, ge=0, le=2)
    http_timeout_seconds: float = Field(default=20.0, gt=0, le=120)
    provider_max_concurrency: int = Field(default=4, ge=1, le=20)
    max_fetch_bytes: int = Field(default=5_242_880, ge=1024, le=52_428_800)

    @field_validator(
        "database_url",
        "gemini_api_key",
        "openalex_mailto",
        "semantic_scholar_api_key",
        "tavily_api_key",
        mode="before",
    )
    @classmethod
    def _empty_string_to_none(cls, value: object) -> object:
        if isinstance(value, str) and value.strip() == "":
            return None
        return value

    @field_validator("cors_allowed_origins")
    @classmethod
    def _reject_wildcard_origin(cls, value: str) -> str:
        origins = [item.strip().rstrip("/") for item in value.split(",") if item.strip()]
        if not origins:
            raise ValueError("CORS_ALLOWED_ORIGINS must contain at least one explicit origin.")
        if "*" in origins:
            raise ValueError("Wildcard '*' origin is not permitted in CORS_ALLOWED_ORIGINS.")
        return ",".join(origins)

    @property
    def cors_allowed_origins_list(self) -> list[str]:
        """Return normalized list of explicitly allowed CORS origins."""
        return [
            item.strip().rstrip("/")
            for item in self.cors_allowed_origins.split(",")
            if item.strip()
        ]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
