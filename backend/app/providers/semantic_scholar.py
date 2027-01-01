"""Semantic Scholar Graph API search provider adapter."""

import asyncio
import logging
from typing import Any

import httpx

from app.core.enums import SourceAccessStatus, SourceType
from app.providers.base import ProviderError, SearchProvider, SearchResult
from app.services.normalization import (
    canonicalize_url,
    normalize_arxiv_id,
    normalize_doi,
    parse_iso_date,
)

logger = logging.getLogger("app.providers.semantic_scholar")

_FIELDS = "paperId,title,authors,abstract,year,publicationDate,venue,externalIds,url,openAccessPdf"


class SemanticScholarSearchProvider(SearchProvider):
    """Queries Semantic Scholar's Graph API paper search endpoint."""

    def __init__(
        self,
        *,
        base_url: str = "https://api.semanticscholar.org/graph/v1",
        api_key: str | None = None,
        timeout_seconds: float = 20.0,
        retry_attempts: int = 2,
        backoff_base_seconds: float = 0.25,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._timeout_seconds = timeout_seconds
        self._retry_attempts = retry_attempts
        self._backoff_base_seconds = backoff_base_seconds
        self._client = client

    @property
    def name(self) -> str:
        return "semantic_scholar"

    @property
    def source_category(self) -> str:
        return "academic"

    @property
    def max_concurrency(self) -> int:
        return 2 if self._api_key else 1

    async def search(self, query: str, limit: int = 10) -> list[SearchResult]:
        url = f"{self._base_url}/paper/search"
        params = {
            "query": query,
            "limit": max(1, min(limit, 50)),
            "fields": _FIELDS,
        }
        headers = {"x-api-key": self._api_key} if self._api_key else {}
        payload = await self._fetch_with_retries(url, params, headers)

        items = payload.get("data")
        if not isinstance(items, list):
            raise ProviderError(
                provider=self.name,
                code="malformed_response",
                message="Semantic Scholar returned an unexpected payload shape.",
            )

        results: list[SearchResult] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            parsed = self._map_item(item)
            if parsed is not None:
                results.append(parsed)
        return results

    async def _fetch_with_retries(
        self,
        url: str,
        params: dict[str, object],
        headers: dict[str, str],
    ) -> dict[str, Any]:
        last_error: ProviderError | None = None

        for attempt in range(self._retry_attempts + 1):
            try:
                if self._client is not None:
                    response = await self._client.get(
                        url, params=params, headers=headers, timeout=self._timeout_seconds
                    )
                else:
                    async with httpx.AsyncClient(timeout=self._timeout_seconds) as client:
                        response = await client.get(url, params=params, headers=headers)
            except httpx.TimeoutException:
                last_error = ProviderError(
                    provider=self.name,
                    code="timeout",
                    message="Semantic Scholar request timed out.",
                    is_retryable=True,
                )
            except httpx.HTTPError:
                last_error = ProviderError(
                    provider=self.name,
                    code="network_error",
                    message="Unable to reach Semantic Scholar API.",
                    is_retryable=True,
                )
            else:
                if response.status_code == 429:
                    last_error = ProviderError(
                        provider=self.name,
                        code="rate_limited",
                        message="Semantic Scholar rate limit reached.",
                        is_rate_limited=True,
                        is_retryable=True,
                    )
                elif response.status_code >= 500:
                    last_error = ProviderError(
                        provider=self.name,
                        code=f"http_{response.status_code}",
                        message="Semantic Scholar returned a server error.",
                        is_retryable=True,
                    )
                elif response.status_code >= 400:
                    raise ProviderError(
                        provider=self.name,
                        code=f"http_{response.status_code}",
                        message="Semantic Scholar rejected the search request.",
                        is_retryable=False,
                    )
                else:
                    try:
                        data = response.json()
                    except ValueError as exc:
                        raise ProviderError(
                            provider=self.name,
                            code="malformed_response",
                            message="Semantic Scholar returned invalid JSON.",
                        ) from exc
                    if not isinstance(data, dict):
                        raise ProviderError(
                            provider=self.name,
                            code="malformed_response",
                            message="Semantic Scholar returned a non-object JSON response.",
                        )
                    return data

            if attempt < self._retry_attempts and last_error.is_retryable:
                await asyncio.sleep(self._backoff_base_seconds * (2**attempt))
            else:
                raise last_error

        raise last_error or ProviderError(
            provider=self.name, code="unknown", message="Semantic Scholar search failed."
        )

    def _map_item(self, item: dict[str, Any]) -> SearchResult | None:
        raw_title = item.get("title")
        if not isinstance(raw_title, str) or not raw_title.strip():
            return None
        title = " ".join(raw_title.split())

        paper_id = item.get("paperId") if isinstance(item.get("paperId"), str) else None
        external_ids = item.get("externalIds") if isinstance(item.get("externalIds"), dict) else {}

        doi = normalize_doi(external_ids.get("DOI"))
        arxiv_id = normalize_arxiv_id(external_ids.get("ArXiv"))

        raw_url = item.get("url")
        if not isinstance(raw_url, str) or not raw_url.strip():
            if doi:
                raw_url = f"https://doi.org/{doi}"
            elif arxiv_id:
                raw_url = f"https://arxiv.org/abs/{arxiv_id}"
            elif paper_id:
                raw_url = f"https://www.semanticscholar.org/paper/{paper_id}"
            else:
                return None

        canonical = canonicalize_url(raw_url)
        if canonical is None:
            return None

        raw_authors = item.get("authors")
        authors: list[str] = []
        if isinstance(raw_authors, list):
            for author in raw_authors:
                if isinstance(author, dict) and isinstance(author.get("name"), str):
                    name = " ".join(author["name"].split())
                    if name:
                        authors.append(name)

        abstract_raw = item.get("abstract")
        abstract = (
            " ".join(abstract_raw.split())
            if isinstance(abstract_raw, str) and abstract_raw.strip()
            else None
        )

        # Do NOT fabricate Jan 1 when only `year` is supplied; preserve year in raw_metadata.
        pub_date = parse_iso_date(item.get("publicationDate"))
        venue_raw = item.get("venue")
        venue = (
            " ".join(venue_raw.split())
            if isinstance(venue_raw, str) and venue_raw.strip()
            else None
        )

        oa_pdf = item.get("openAccessPdf")
        pdf_url = None
        if isinstance(oa_pdf, dict) and isinstance(oa_pdf.get("url"), str):
            pdf_url = canonicalize_url(oa_pdf["url"])

        if pdf_url:
            access_status = SourceAccessStatus.FULL_TEXT_ACCESSIBLE
        elif abstract:
            access_status = SourceAccessStatus.ABSTRACT_ONLY
        else:
            access_status = SourceAccessStatus.METADATA_ONLY

        return SearchResult(
            provider=self.name,
            title=title,
            authors=authors,
            abstract=abstract,
            publication_date=pub_date,
            venue=venue,
            doi=doi,
            arxiv_id=arxiv_id,
            semantic_scholar_id=paper_id,
            canonical_url=canonical,
            source_type=SourceType.PREPRINT if arxiv_id and not venue else SourceType.PAPER,
            access_status=access_status,
            raw_metadata={
                "paperId": paper_id,
                "year": item.get("year"),
                "publicationDate": item.get("publicationDate"),
                "externalIds": external_ids,
                "pdf_url": pdf_url,
            },
        )
