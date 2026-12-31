"""Source metadata normalization and conservative deduplication logic."""

import re
from datetime import date
from difflib import SequenceMatcher
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from app.core.enums import SourceAccessStatus
from app.providers.base import SearchResult

_DOI_PREFIX_RE = re.compile(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", re.IGNORECASE)
_ARXIV_URL_RE = re.compile(r"https?://(?:export\.)?arxiv\.org/(?:abs|pdf)/", re.IGNORECASE)
_ARXIV_VERSION_RE = re.compile(r"v\d+$", re.IGNORECASE)
_NON_ALNUM_RE = re.compile(r"[^a-z0-9\s]+")

_TRACKING_QUERY_PARAMS = frozenset({"fbclid", "gclid", "mc_cid", "mc_eid", "ref"})

_ACCESS_RANK: dict[SourceAccessStatus, int] = {
    SourceAccessStatus.INACCESSIBLE: 0,
    SourceAccessStatus.METADATA_ONLY: 1,
    SourceAccessStatus.ABSTRACT_ONLY: 2,
    SourceAccessStatus.FULL_TEXT_ACCESSIBLE: 3,
}


def normalize_doi(raw: object) -> str | None:
    """Normalize a DOI string to lowercase bare identifier, or None if invalid."""
    if not isinstance(raw, str):
        return None
    cleaned = _DOI_PREFIX_RE.sub("", raw.strip()).rstrip(".,; ").lower()
    if not cleaned or not cleaned.startswith("10."):
        return None
    return cleaned


def normalize_arxiv_id(raw: object) -> str | None:
    """Normalize an arXiv identifier or URL, stripping version suffix (e.g. v2)."""
    if not isinstance(raw, str):
        return None
    cleaned = _ARXIV_URL_RE.sub("", raw.strip())
    cleaned = cleaned.removesuffix(".pdf").strip("/")
    cleaned = _ARXIV_VERSION_RE.sub("", cleaned).strip()
    if not cleaned:
        return None
    return cleaned.lower()


def canonicalize_url(raw: object) -> str | None:
    """Normalize an HTTP/HTTPS URL, stripping fragments and tracking query parameters."""
    if not isinstance(raw, str):
        return None
    candidate = raw.strip()
    if not candidate:
        return None

    parts = urlsplit(candidate)
    scheme = parts.scheme.lower()
    if scheme not in {"http", "https"} or not parts.netloc:
        return None

    netloc = parts.netloc.lower()
    if netloc.endswith(":80") and scheme == "http":
        netloc = netloc[:-3]
    elif netloc.endswith(":443") and scheme == "https":
        netloc = netloc[:-4]

    path = parts.path or "/"
    if len(path) > 1:
        path = path.rstrip("/")

    filtered_query = [
        (key, value)
        for key, value in parse_qsl(parts.query, keep_blank_values=False)
        if not key.lower().startswith("utm_") and key.lower() not in _TRACKING_QUERY_PARAMS
    ]
    filtered_query.sort()
    query = urlencode(filtered_query)

    return urlunsplit((scheme, netloc, path, query, ""))


def parse_iso_date(raw: object) -> date | None:
    """Parse strict YYYY-MM-DD dates; never fabricate missing month/day values."""
    if not isinstance(raw, str):
        return None
    candidate = raw.strip()
    if len(candidate) != 10:
        return None
    try:
        return date.fromisoformat(candidate)
    except ValueError:
        return None


def normalize_title(title: str) -> str:
    """Lowercase and strip punctuation from a title for conservative matching."""
    lowered = _NON_ALNUM_RE.sub(" ", title.lower())
    return " ".join(lowered.split())


def _author_last_names(authors: list[str]) -> set[str]:
    names: set[str] = set()
    for author in authors:
        tokens = _NON_ALNUM_RE.sub(" ", author.lower()).split()
        if tokens:
            names.add(tokens[-1])
    return names


def titles_match_conservatively(
    title_a: str,
    authors_a: list[str],
    title_b: str,
    authors_b: list[str],
) -> bool:
    """Match titles only when nearly identical and authors do not conflict."""
    norm_a = normalize_title(title_a)
    norm_b = normalize_title(title_b)
    if not norm_a or not norm_b:
        return False

    exact = norm_a == norm_b
    similarity = 1.0 if exact else SequenceMatcher(None, norm_a, norm_b).ratio()
    if similarity < 0.94:
        return False

    last_a = _author_last_names(authors_a)
    last_b = _author_last_names(authors_b)
    if last_a and last_b:
        return bool(last_a & last_b)
    # Without author overlap evidence, require an exact normalized title match.
    return exact


def choose_higher_access_status(
    current: SourceAccessStatus, incoming: SourceAccessStatus
) -> SourceAccessStatus:
    """Return whichever access status represents richer accessible content."""
    return incoming if _ACCESS_RANK[incoming] > _ACCESS_RANK[current] else current


def _is_duplicate_pair(existing: SearchResult, incoming: SearchResult) -> bool:
    if existing.doi and incoming.doi and existing.doi == incoming.doi:
        return True
    if existing.arxiv_id and incoming.arxiv_id and existing.arxiv_id == incoming.arxiv_id:
        return True
    if (
        existing.semantic_scholar_id
        and incoming.semantic_scholar_id
        and existing.semantic_scholar_id == incoming.semantic_scholar_id
    ):
        return True
    if existing.canonical_url == incoming.canonical_url:
        return True
    return titles_match_conservatively(
        existing.title, existing.authors, incoming.title, incoming.authors
    )


def build_provider_metadata(result: SearchResult) -> dict[str, Any]:
    """Wrap raw provider metadata under its provider key without flattening."""
    return {
        "providers": {
            result.provider: dict(result.raw_metadata),
        }
    }


def merge_search_results(existing: SearchResult, incoming: SearchResult) -> SearchResult:
    """Merge duplicate SearchResult records while preserving all provider metadata."""
    merged_providers: dict[str, Any] = {}
    existing_providers = existing.raw_metadata.get("providers")
    if isinstance(existing_providers, dict):
        merged_providers.update(existing_providers)
    else:
        merged_providers[existing.provider] = dict(existing.raw_metadata)

    incoming_providers = incoming.raw_metadata.get("providers")
    if isinstance(incoming_providers, dict):
        merged_providers.update(incoming_providers)
    else:
        merged_providers[incoming.provider] = dict(incoming.raw_metadata)

    abstract = existing.abstract
    if not abstract or (incoming.abstract and len(incoming.abstract) > len(abstract)):
        abstract = incoming.abstract

    authors = (
        existing.authors if len(existing.authors) >= len(incoming.authors) else incoming.authors
    )

    return existing.model_copy(
        update={
            "authors": authors,
            "abstract": abstract,
            "publication_date": existing.publication_date or incoming.publication_date,
            "venue": existing.venue or incoming.venue,
            "doi": existing.doi or incoming.doi,
            "arxiv_id": existing.arxiv_id or incoming.arxiv_id,
            "semantic_scholar_id": existing.semantic_scholar_id or incoming.semantic_scholar_id,
            "access_status": choose_higher_access_status(
                existing.access_status, incoming.access_status
            ),
            "raw_metadata": {"providers": merged_providers},
        }
    )


def deduplicate_results(results: list[SearchResult]) -> list[SearchResult]:
    """Deduplicate normalized SearchResult items in priority order (DOI -> ID -> URL -> title)."""
    deduped: list[SearchResult] = []
    for item in results:
        normalized_item = item.model_copy(
            update={
                "doi": normalize_doi(item.doi),
                "arxiv_id": normalize_arxiv_id(item.arxiv_id),
                "canonical_url": canonicalize_url(item.canonical_url) or item.canonical_url,
                "raw_metadata": build_provider_metadata(item),
            }
        )
        matched_index: int | None = None
        for idx, existing in enumerate(deduped):
            if _is_duplicate_pair(existing, normalized_item):
                matched_index = idx
                break
        if matched_index is not None:
            deduped[matched_index] = merge_search_results(deduped[matched_index], normalized_item)
        else:
            deduped.append(normalized_item)
    return deduped
