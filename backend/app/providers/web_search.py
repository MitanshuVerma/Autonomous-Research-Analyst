"""Tavily web search provider adapter."""

import asyncio
import logging
from typing import Any

import httpx

from app.core.enums import SourceAccessStatus, SourceType
from app.providers.base import ProviderError, SearchProvider, SearchResult
from app.services.normalization import canonicalize_url, parse_iso_date

logger = logging.getLogger("app.providers.web_search")


class TavilySearchProvider(SearchProvider):
    """Queries Tavily Search API for relevant institutional reports and web sources."""

    def __init__(
        self,
        *,
        api_key: str,
        api_url: str = "https://api.tavily.com/search",
        timeout_seconds: float = 20.0,
        retry_attempts: int = 2,
        backoff_base_seconds: float = 0.25,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._api_key = api_key
        self._api_url = api_url
        self._timeout_seconds = timeout_seconds
        self._retry_attempts = retry_attempts
        self._backoff_base_seconds = backoff_base_seconds
        self._client = client

    @property
    def name(self) -> str:
        return "tavily"

    @property
    def source_category(self) -> str:
        return "web"

    @property
    def max_concurrency(self) -> int:
        return 2

    async def search(self, query: str, limit: int = 10) -> list[SearchResult]:
        body = {
            "api_key": self._api_key,
            "query": query,
            "max_results": max(1, min(limit, 20)),
            "search_depth": "basic",
            "include_raw_content": False,
        }
        payload = await self._fetch_with_retries(body)

        items = payload.get("results")
        if not isinstance(items, list):
            raise ProviderError(
                provider=self.name,
                code="malformed_response",
                message="Web search provider returned an unexpected payload shape.",
            )

        results: list[SearchResult] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            parsed = self._map_item(item)
            if parsed is not None:
                results.append(parsed)
        return results

    async def _fetch_with_retries(self, body: dict[str, Any]) -> dict[str, Any]:
        last_error: ProviderError | None = None

        for attempt in range(self._retry_attempts + 1):
            try:
                if self._client is not None:
                    response = await self._client.post(
                        self._api_url, json=body, timeout=self._timeout_seconds
                    )
                else:
                    async with httpx.AsyncClient(timeout=self._timeout_seconds) as client:
                        response = await client.post(self._api_url, json=body)
            except httpx.TimeoutException:
                last_error = ProviderError(
                    provider=self.name,
                    code="timeout",
                    message="Web search request timed out.",
                    is_retryable=True,
                )
            except httpx.HTTPError:
                last_error = ProviderError(
                    provider=self.name,
                    code="network_error",
                    message="Unable to reach web search provider.",
                    is_retryable=True,
                )
            else:
                if response.status_code == 429:
                    last_error = ProviderError(
                        provider=self.name,
                        code="rate_limited",
                        message="Web search rate limit reached.",
                        is_rate_limited=True,
                        is_retryable=True,
                    )
                elif response.status_code >= 500:
                    last_error = ProviderError(
                        provider=self.name,
                        code=f"http_{response.status_code}",
                        message="Web search provider returned a server error.",
                        is_retryable=True,
                    )
                elif response.status_code >= 400:
                    raise ProviderError(
                        provider=self.name,
                        code=f"http_{response.status_code}",
                        message="Web search provider rejected the request.",
                        is_retryable=False,
                    )
                else:
                    try:
                        data = response.json()
                    except ValueError as exc:
                        raise ProviderError(
                            provider=self.name,
                            code="malformed_response",
                            message="Web search provider returned invalid JSON.",
                        ) from exc
                    if not isinstance(data, dict):
                        raise ProviderError(
                            provider=self.name,
                            code="malformed_response",
                            message="Web search provider returned a non-object JSON response.",
                        )
                    return data

            if attempt < self._retry_attempts and last_error.is_retryable:
                await asyncio.sleep(self._backoff_base_seconds * (2**attempt))
            else:
                raise last_error

        raise last_error or ProviderError(
            provider=self.name, code="unknown", message="Web search failed."
        )

    def _map_item(self, item: dict[str, Any]) -> SearchResult | None:
        raw_url = item.get("url")
        raw_title = item.get("title")
        if not isinstance(raw_url, str) or not isinstance(raw_title, str):
            return None

        canonical = canonicalize_url(raw_url)
        title = " ".join(raw_title.split())
        if canonical is None or not title:
            return None

        content_raw = item.get("content")
        snippet = (
            " ".join(content_raw.split())
            if isinstance(content_raw, str) and content_raw.strip()
            else None
        )

        published_raw = item.get("published_date")
        pub_date = (
            parse_iso_date(published_raw[:10])
            if isinstance(published_raw, str) and len(published_raw) >= 10
            else None
        )

        return SearchResult(
            provider=self.name,
            title=title,
            authors=[],
            abstract=snippet,
            publication_date=pub_date,
            venue=None,
            canonical_url=canonical,
            source_type=SourceType.WEBPAGE,
            access_status=(
                SourceAccessStatus.ABSTRACT_ONLY if snippet else SourceAccessStatus.METADATA_ONLY
            ),
            raw_metadata={
                "score": item.get("score"),
                "published_date": published_raw,
            },
        )
