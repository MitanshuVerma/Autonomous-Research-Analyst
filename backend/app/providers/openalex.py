"""OpenAlex API search provider adapter (no API key required)."""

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

logger = logging.getLogger("app.providers.openalex")

_SELECT_FIELDS = (
    "id,doi,title,display_name,publication_year,publication_date,type,"
    "authorships,primary_location,best_oa_location,open_access,abstract_inverted_index,ids"
)


def reconstruct_abstract_inverted_index(inverted_index: Any) -> str | None:
    """Reconstruct readable abstract text from OpenAlex's inverted-index mapping."""
    if not isinstance(inverted_index, dict) or not inverted_index:
        return None
    positioned: list[tuple[int, str]] = []
    for word, positions in inverted_index.items():
        if not isinstance(word, str) or not isinstance(positions, list):
            continue
        for pos in positions:
            if isinstance(pos, int) and pos >= 0:
                positioned.append((pos, word))
    if not positioned:
        return None
    positioned.sort(key=lambda pair: pair[0])
    text = " ".join(word for _, word in positioned)
    cleaned = " ".join(text.split())
    return cleaned or None


class OpenAlexSearchProvider(SearchProvider):
    """Queries OpenAlex's open scholarly works API (free, no key required)."""

    def __init__(
        self,
        *,
        base_url: str = "https://api.openalex.org",
        mailto: str | None = None,
        timeout_seconds: float = 20.0,
        retry_attempts: int = 2,
        backoff_base_seconds: float = 0.25,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._mailto = mailto.strip() if mailto and mailto.strip() else None
        self._timeout_seconds = timeout_seconds
        self._retry_attempts = retry_attempts
        self._backoff_base_seconds = backoff_base_seconds
        self._client = client

    @property
    def name(self) -> str:
        return "openalex"

    @property
    def source_category(self) -> str:
        return "academic"

    @property
    def max_concurrency(self) -> int:
        return 3

    async def search(self, query: str, limit: int = 10) -> list[SearchResult]:
        url = f"{self._base_url}/works"
        params: dict[str, object] = {
            "search": query,
            "per-page": max(1, min(limit, 50)),
            "select": _SELECT_FIELDS,
        }
        if self._mailto:
            params["mailto"] = self._mailto
        headers = {"User-Agent": "VeritasResearch/1.0 (academic-research-assistant)"}
        if self._mailto:
            headers["User-Agent"] = f"VeritasResearch/1.0 (mailto:{self._mailto})"

        payload = await self._fetch_with_retries(url, params, headers)
        items = payload.get("results")
        if not isinstance(items, list):
            raise ProviderError(
                provider=self.name,
                code="malformed_response",
                message="OpenAlex returned an unexpected payload shape.",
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
                    message="OpenAlex request timed out.",
                    is_retryable=True,
                )
            except httpx.HTTPError:
                last_error = ProviderError(
                    provider=self.name,
                    code="network_error",
                    message="Unable to reach OpenAlex API.",
                    is_retryable=True,
                )
            else:
                if response.status_code == 429:
                    last_error = ProviderError(
                        provider=self.name,
                        code="rate_limited",
                        message="OpenAlex rate limit reached.",
                        is_rate_limited=True,
                        is_retryable=True,
                    )
                elif response.status_code >= 500:
                    last_error = ProviderError(
                        provider=self.name,
                        code=f"http_{response.status_code}",
                        message="OpenAlex returned a server error.",
                        is_retryable=True,
                    )
                elif response.status_code >= 400:
                    raise ProviderError(
                        provider=self.name,
                        code=f"http_{response.status_code}",
                        message="OpenAlex rejected the search request.",
                        is_retryable=False,
                    )
                else:
                    try:
                        data = response.json()
                    except ValueError as exc:
                        raise ProviderError(
                            provider=self.name,
                            code="malformed_response",
                            message="OpenAlex returned invalid JSON.",
                        ) from exc
                    if not isinstance(data, dict):
                        raise ProviderError(
                            provider=self.name,
                            code="malformed_response",
                            message="OpenAlex returned a non-object JSON response.",
                        )
                    return data

            if attempt < self._retry_attempts and last_error.is_retryable:
                await asyncio.sleep(self._backoff_base_seconds * (2**attempt))
            else:
                raise last_error

        raise last_error or ProviderError(
            provider=self.name, code="unknown", message="OpenAlex search failed."
        )

    def _map_item(self, item: dict[str, Any]) -> SearchResult | None:
        raw_title = item.get("display_name") or item.get("title")
        if not isinstance(raw_title, str) or not raw_title.strip():
            return None
        title = " ".join(raw_title.split())

        ids = item.get("ids") if isinstance(item.get("ids"), dict) else {}
        doi = normalize_doi(item.get("doi") or ids.get("doi"))
        arxiv_id = normalize_arxiv_id(ids.get("arxiv"))
        if arxiv_id is None and doi and "arxiv." in doi:
            arxiv_id = normalize_arxiv_id(doi.split("arxiv.", 1)[1])

        primary_loc = (
            item.get("primary_location") if isinstance(item.get("primary_location"), dict) else {}
        )
        best_oa = (
            item.get("best_oa_location") if isinstance(item.get("best_oa_location"), dict) else {}
        )
        open_access = item.get("open_access") if isinstance(item.get("open_access"), dict) else {}

        pdf_url: str | None = None
        for candidate_pdf in (best_oa.get("pdf_url"), primary_loc.get("pdf_url")):
            if isinstance(candidate_pdf, str) and candidate_pdf.strip():
                pdf_url = canonicalize_url(candidate_pdf)
                if pdf_url:
                    break

        landing_url = (
            best_oa.get("landing_page_url")
            or primary_loc.get("landing_page_url")
            or open_access.get("oa_url")
        )
        raw_url: str | None = landing_url if isinstance(landing_url, str) else None
        if not raw_url:
            if doi:
                raw_url = f"https://doi.org/{doi}"
            elif arxiv_id:
                raw_url = f"https://arxiv.org/abs/{arxiv_id}"
            elif isinstance(item.get("id"), str):
                raw_url = item["id"]
            else:
                return None

        canonical = canonicalize_url(raw_url)
        if canonical is None:
            return None

        authors: list[str] = []
        raw_authorships = item.get("authorships")
        if isinstance(raw_authorships, list):
            for entry in raw_authorships:
                if not isinstance(entry, dict):
                    continue
                author_obj = entry.get("author")
                if isinstance(author_obj, dict) and isinstance(author_obj.get("display_name"), str):
                    name = " ".join(author_obj["display_name"].split())
                    if name:
                        authors.append(name)

        abstract = reconstruct_abstract_inverted_index(item.get("abstract_inverted_index"))

        pub_date = parse_iso_date(item.get("publication_date"))
        raw_year = item.get("publication_year")
        pub_year = raw_year if isinstance(raw_year, int) else (pub_date.year if pub_date else None)

        source_obj = (
            primary_loc.get("source") if isinstance(primary_loc.get("source"), dict) else {}
        )
        venue = (
            " ".join(source_obj["display_name"].split())
            if isinstance(source_obj.get("display_name"), str)
            and source_obj["display_name"].strip()
            else None
        )

        work_type = str(item.get("type") or "").lower()
        if work_type == "preprint" or arxiv_id:
            source_type = SourceType.PREPRINT
        elif work_type in {
            "article",
            "book-chapter",
            "proceedings-article",
            "review",
            "dissertation",
        }:
            source_type = SourceType.PAPER
        else:
            source_type = SourceType.OTHER

        if pdf_url:
            access_status = SourceAccessStatus.FULL_TEXT_ACCESSIBLE
        elif abstract:
            access_status = SourceAccessStatus.ABSTRACT_ONLY
        else:
            access_status = SourceAccessStatus.METADATA_ONLY

        return SearchResult(
            provider=self.name,
            title=title,
            canonical_url=canonical,
            authors=authors,
            abstract=abstract,
            publication_date=pub_date,
            publication_year=pub_year,
            venue=venue,
            doi=doi,
            arxiv_id=arxiv_id,
            source_type=source_type,
            access_status=access_status,
            raw_metadata={
                "openalex_id": item.get("id"),
                "type": work_type or None,
                "pdf_url": pdf_url,
            },
        )
