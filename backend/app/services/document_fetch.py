"""SSRF-safe, size- and redirect-bounded document fetcher respecting access restrictions."""

import hashlib
import logging
from dataclasses import dataclass
from typing import Literal
from urllib.parse import urljoin

import httpx

from app.core.security import DNSResolver, UnsafeURLError, _default_dns_resolver, validate_safe_url

logger = logging.getLogger("app.services.document_fetch")

ALLOWED_CONTENT_TYPES = frozenset(
    {
        "application/pdf",
        "text/html",
        "application/xhtml+xml",
        "text/plain",
    }
)
_REDIRECT_STATUSES = frozenset({301, 302, 303, 307, 308})
_RESTRICTED_STATUSES = frozenset({401, 402, 403, 451})

FetchStatus = Literal[
    "ok",
    "paywalled_or_restricted",
    "unsafe_url",
    "unsupported_content_type",
    "too_large",
    "too_many_redirects",
    "http_error",
    "network_error",
    "timeout",
]


@dataclass(frozen=True, slots=True)
class FetchOutcome:
    """Outcome of attempting to lawfully fetch one source URL."""

    status: FetchStatus
    final_url: str
    content_type: str | None = None
    data: bytes | None = None
    content_hash: str | None = None
    error_message: str | None = None


def _normalize_content_type(header_value: str | None) -> str:
    if not header_value:
        return ""
    return header_value.split(";", 1)[0].strip().lower()


async def fetch_document(
    url: str,
    *,
    timeout_seconds: float = 20.0,
    max_bytes: int = 5_242_880,
    max_redirects: int = 5,
    resolver: DNSResolver = _default_dns_resolver,
    client: httpx.AsyncClient | None = None,
) -> FetchOutcome:
    """Safely fetch an openly accessible PDF/HTML/plain-text document.

    - Revalidates every redirect hop against SSRF rules.
    - Respects paywall/auth HTTP responses (401/402/403/451) without bypass attempts.
    - Enforces content-type, response-size, timeout, and redirect caps.
    """
    current_url = url
    headers = {
        "User-Agent": "VeritasResearchBot/0.1 (student academic research tool)",
        "Accept": "application/pdf, text/html, application/xhtml+xml, text/plain;q=0.8",
    }

    owns_client = client is None
    active_client = client or httpx.AsyncClient(
        timeout=timeout_seconds,
        follow_redirects=False,
    )

    try:
        for _hop in range(max_redirects + 1):
            try:
                validate_safe_url(current_url, resolver=resolver)
            except UnsafeURLError as exc:
                logger.warning("fetch.unsafe_url", extra={"reason": str(exc)})
                return FetchOutcome(
                    status="unsafe_url",
                    final_url=current_url,
                    error_message=str(exc),
                )

            try:
                async with active_client.stream(
                    "GET",
                    current_url,
                    headers=headers,
                    timeout=timeout_seconds,
                    follow_redirects=False,
                ) as response:
                    if response.status_code in _REDIRECT_STATUSES:
                        location = response.headers.get("location")
                        if not location:
                            return FetchOutcome(
                                status="http_error",
                                final_url=current_url,
                                error_message="Redirect response missing Location header.",
                            )
                        current_url = urljoin(current_url, location)
                        continue

                    if response.status_code in _RESTRICTED_STATUSES:
                        return FetchOutcome(
                            status="paywalled_or_restricted",
                            final_url=current_url,
                            error_message=(
                                f"Access restricted by source (HTTP {response.status_code})."
                            ),
                        )

                    if response.status_code >= 400:
                        return FetchOutcome(
                            status="http_error",
                            final_url=current_url,
                            error_message=f"Source returned HTTP {response.status_code}.",
                        )

                    content_type = _normalize_content_type(response.headers.get("content-type"))
                    if content_type not in ALLOWED_CONTENT_TYPES:
                        return FetchOutcome(
                            status="unsupported_content_type",
                            final_url=current_url,
                            content_type=content_type or None,
                            error_message=(
                                f"Unsupported content type '{content_type or 'unknown'}'."
                            ),
                        )

                    declared_len = response.headers.get("content-length")
                    if declared_len and declared_len.isdigit() and int(declared_len) > max_bytes:
                        return FetchOutcome(
                            status="too_large",
                            final_url=current_url,
                            content_type=content_type,
                            error_message=f"Document exceeds maximum size of {max_bytes} bytes.",
                        )

                    chunks: list[bytes] = []
                    total = 0
                    async for chunk in response.aiter_bytes():
                        total += len(chunk)
                        if total > max_bytes:
                            return FetchOutcome(
                                status="too_large",
                                final_url=current_url,
                                content_type=content_type,
                                error_message=(
                                    f"Document exceeds maximum size of {max_bytes} bytes."
                                ),
                            )
                        chunks.append(chunk)

                    raw_bytes = b"".join(chunks)
                    return FetchOutcome(
                        status="ok",
                        final_url=current_url,
                        content_type=content_type,
                        data=raw_bytes,
                        content_hash=hashlib.sha256(raw_bytes).hexdigest(),
                    )
            except httpx.TimeoutException:
                return FetchOutcome(
                    status="timeout",
                    final_url=current_url,
                    error_message="Document request timed out.",
                )
            except httpx.HTTPError:
                return FetchOutcome(
                    status="network_error",
                    final_url=current_url,
                    error_message="Network error while fetching document.",
                )

        return FetchOutcome(
            status="too_many_redirects",
            final_url=current_url,
            error_message=f"Exceeded maximum redirect limit ({max_redirects}).",
        )
    finally:
        if owns_client:
            await active_client.aclose()
