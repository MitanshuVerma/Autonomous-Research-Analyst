"""arXiv Atom API search provider adapter."""

import asyncio
import logging
import xml.etree.ElementTree as ET

import httpx

from app.core.enums import SourceAccessStatus, SourceType
from app.providers.base import ProviderError, SearchProvider, SearchResult
from app.services.normalization import (
    canonicalize_url,
    normalize_arxiv_id,
    normalize_doi,
    parse_iso_date,
)

logger = logging.getLogger("app.providers.arxiv")

_ATOM_NS = {"atom": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}


class ArxivSearchProvider(SearchProvider):
    """Queries the official arXiv Atom API and maps entries into SearchResult."""

    def __init__(
        self,
        *,
        base_url: str = "https://export.arxiv.org/api/query",
        timeout_seconds: float = 20.0,
        retry_attempts: int = 2,
        backoff_base_seconds: float = 0.25,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._base_url = base_url
        self._timeout_seconds = timeout_seconds
        self._retry_attempts = retry_attempts
        self._backoff_base_seconds = backoff_base_seconds
        self._client = client

    @property
    def name(self) -> str:
        return "arxiv"

    @property
    def source_category(self) -> str:
        return "academic"

    @property
    def max_concurrency(self) -> int:
        return 1

    async def search(self, query: str, limit: int = 10) -> list[SearchResult]:
        params = {
            "search_query": f"all:{query}",
            "start": 0,
            "max_results": max(1, min(limit, 50)),
            "sortBy": "relevance",
            "sortOrder": "descending",
        }

        response_text = await self._fetch_with_retries(params)
        return self._parse_feed(response_text)

    async def _fetch_with_retries(self, params: dict[str, object]) -> str:
        last_error: ProviderError | None = None

        for attempt in range(self._retry_attempts + 1):
            try:
                if self._client is not None:
                    response = await self._client.get(
                        self._base_url, params=params, timeout=self._timeout_seconds
                    )
                else:
                    async with httpx.AsyncClient(timeout=self._timeout_seconds) as client:
                        response = await client.get(self._base_url, params=params)
            except httpx.TimeoutException:
                last_error = ProviderError(
                    provider=self.name,
                    code="timeout",
                    message="arXiv request timed out.",
                    is_retryable=True,
                )
            except httpx.HTTPError:
                last_error = ProviderError(
                    provider=self.name,
                    code="network_error",
                    message="Unable to reach arXiv API.",
                    is_retryable=True,
                )
            else:
                if response.status_code == 429:
                    last_error = ProviderError(
                        provider=self.name,
                        code="rate_limited",
                        message="arXiv rate limit reached.",
                        is_rate_limited=True,
                        is_retryable=True,
                    )
                elif response.status_code >= 500:
                    last_error = ProviderError(
                        provider=self.name,
                        code=f"http_{response.status_code}",
                        message="arXiv returned a server error.",
                        is_retryable=True,
                    )
                elif response.status_code >= 400:
                    raise ProviderError(
                        provider=self.name,
                        code=f"http_{response.status_code}",
                        message="arXiv rejected the search request.",
                        is_retryable=False,
                    )
                else:
                    return response.text

            if attempt < self._retry_attempts and last_error.is_retryable:
                await asyncio.sleep(self._backoff_base_seconds * (2**attempt))
            else:
                raise last_error

        raise last_error or ProviderError(
            provider=self.name, code="unknown", message="arXiv search failed."
        )

    def _parse_feed(self, xml_text: str) -> list[SearchResult]:
        if "<!DOCTYPE" in xml_text.upper() or "<!ENTITY" in xml_text.upper():
            raise ProviderError(
                provider=self.name,
                code="unsafe_xml",
                message="arXiv returned an unsafe XML payload.",
            )
        try:
            root = ET.fromstring(xml_text)
        except ET.ParseError as exc:
            raise ProviderError(
                provider=self.name,
                code="malformed_response",
                message="arXiv returned malformed XML.",
            ) from exc

        results: list[SearchResult] = []
        for entry in root.findall("atom:entry", _ATOM_NS):
            parsed = self._parse_entry(entry)
            if parsed is not None:
                results.append(parsed)
        return results

    def _parse_entry(self, entry: ET.Element) -> SearchResult | None:
        raw_id = (entry.findtext("atom:id", default="", namespaces=_ATOM_NS) or "").strip()
        raw_title = (entry.findtext("atom:title", default="", namespaces=_ATOM_NS) or "").strip()
        title = " ".join(raw_title.split())
        if not title or not raw_id:
            return None

        arxiv_id = normalize_arxiv_id(raw_id)
        canonical = canonicalize_url(
            f"https://arxiv.org/abs/{arxiv_id}" if arxiv_id else raw_id
        )
        if canonical is None:
            return None

        raw_summary = (
            entry.findtext("atom:summary", default="", namespaces=_ATOM_NS) or ""
        ).strip()
        abstract = " ".join(raw_summary.split()) or None

        authors = [
            " ".join((author.findtext("atom:name", default="", namespaces=_ATOM_NS) or "").split())
            for author in entry.findall("atom:author", _ATOM_NS)
        ]
        authors = [name for name in authors if name]

        published_raw = (
            entry.findtext("atom:published", default="", namespaces=_ATOM_NS) or ""
        ).strip()
        publication_date = parse_iso_date(published_raw[:10]) if len(published_raw) >= 10 else None

        doi_raw = (entry.findtext("arxiv:doi", default="", namespaces=_ATOM_NS) or "").strip()
        doi = normalize_doi(doi_raw) if doi_raw else None

        journal_ref = (
            entry.findtext("arxiv:journal_ref", default="", namespaces=_ATOM_NS) or ""
        ).strip() or None

        pdf_url: str | None = None
        for link in entry.findall("atom:link", _ATOM_NS):
            if link.attrib.get("title") == "pdf" or link.attrib.get("type") == "application/pdf":
                href = link.attrib.get("href")
                if href:
                    pdf_url = canonicalize_url(href)
                    break

        categories = [
            cat.attrib["term"]
            for cat in entry.findall("atom:category", _ATOM_NS)
            if cat.attrib.get("term")
        ]

        if pdf_url:
            access_status = SourceAccessStatus.FULL_TEXT_ACCESSIBLE
        elif abstract:
            access_status = SourceAccessStatus.ABSTRACT_ONLY
        else:
            access_status = SourceAccessStatus.METADATA_ONLY

        raw_metadata = {
            "raw_id": raw_id,
            "published_raw": published_raw or None,
            "pdf_url": pdf_url,
            "categories": categories,
            "journal_ref": journal_ref,
        }

        return SearchResult(
            provider=self.name,
            title=title,
            authors=authors,
            abstract=abstract,
            publication_date=publication_date,
            venue=journal_ref or "arXiv",
            doi=doi,
            arxiv_id=arxiv_id,
            canonical_url=canonical,
            source_type=SourceType.PREPRINT,
            access_status=access_status,
            raw_metadata=raw_metadata,
        )
