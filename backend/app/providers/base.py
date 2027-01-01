"""Provider-neutral search result schema, error types, and adapter interface."""

from abc import ABC, abstractmethod
from datetime import date
from typing import Any

from pydantic import BaseModel, Field

from app.core.enums import SourceAccessStatus, SourceType


class SearchResult(BaseModel):
    """Normalized source candidate returned by any SearchProvider adapter."""

    provider: str
    title: str
    authors: list[str] = Field(default_factory=list)
    abstract: str | None = None
    publication_date: date | None = None
    venue: str | None = None
    doi: str | None = None
    arxiv_id: str | None = None
    semantic_scholar_id: str | None = None
    canonical_url: str
    source_type: SourceType = SourceType.OTHER
    access_status: SourceAccessStatus = SourceAccessStatus.METADATA_ONLY
    raw_metadata: dict[str, Any] = Field(default_factory=dict)


class ProviderError(Exception):
    """Safe, normalized failure raised by a search provider adapter."""

    def __init__(
        self,
        *,
        provider: str,
        code: str,
        message: str,
        is_rate_limited: bool = False,
        is_retryable: bool = False,
    ) -> None:
        super().__init__(message)
        self.provider = provider
        self.code = code
        self.message = message
        self.is_rate_limited = is_rate_limited
        self.is_retryable = is_retryable


class SearchProvider(ABC):
    """Abstract interface isolating orchestration from vendor-specific search APIs."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Stable machine-readable provider identifier (e.g. 'arxiv')."""

    @property
    @abstractmethod
    def source_category(self) -> str:
        """Either 'academic' or 'web' to align with user scope preferences."""

    @property
    def max_concurrency(self) -> int:
        """Per-provider concurrency cap."""
        return 2

    @abstractmethod
    async def search(self, query: str, limit: int = 10) -> list[SearchResult]:
        """Execute a single bounded search query and return normalized results."""
