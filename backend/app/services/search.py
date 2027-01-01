"""Concurrent multi-provider search orchestration with failure isolation and audit logging."""

import asyncio
import logging
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import Settings
from app.core.enums import (
    MAX_GAP_SEARCH_ROUNDS,
    EventType,
    SearchRunStatus,
    SessionStatus,
)
from app.core.errors import ConflictError, ValidationAppError
from app.db.models.evidence import SearchRun, Source
from app.db.models.session import ResearchPlan, SubQuestion
from app.providers.arxiv import ArxivSearchProvider
from app.providers.base import ProviderError, SearchProvider, SearchResult
from app.providers.openalex import OpenAlexSearchProvider
from app.providers.semantic_scholar import SemanticScholarSearchProvider
from app.providers.web_search import TavilySearchProvider
from app.services.event_publisher import publish_event
from app.services.normalization import (
    choose_higher_access_status,
    deduplicate_results,
    titles_match_conservatively,
)
from app.services.sessions import get_session

logger = logging.getLogger("app.services.search")


@dataclass(frozen=True, slots=True)
class SearchTaskOutcome:
    """Result or safe failure captured for one (sub_question, provider, query) search call."""

    sub_question_id: UUID | None
    provider: str
    query: str
    status: SearchRunStatus
    results: list[SearchResult] = field(default_factory=list)
    duration_ms: int = 0
    error_code: str | None = None
    error_summary: str | None = None
    started_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    completed_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass(frozen=True, slots=True)
class SearchRoundSummary:
    """Summary returned after a search round persists runs and normalized sources."""

    round_number: int
    total_queries: int
    succeeded_queries: int
    failed_queries: int
    skipped_providers: list[str]
    added_sources: int
    updated_sources: int
    sources: list[Source]


def build_configured_search_providers(settings: Settings) -> tuple[list[SearchProvider], list[str]]:
    """Build active search provider adapters and report any unconfigured/skipped providers."""
    providers: list[SearchProvider] = [
        ArxivSearchProvider(
            base_url=settings.arxiv_api_base_url,
            timeout_seconds=settings.http_timeout_seconds,
            retry_attempts=settings.search_retry_attempts,
        ),
        OpenAlexSearchProvider(
            base_url=settings.openalex_api_base_url,
            mailto=settings.openalex_mailto,
            timeout_seconds=settings.http_timeout_seconds,
            retry_attempts=settings.search_retry_attempts,
        ),
    ]
    skipped: list[str] = []

    if settings.semantic_scholar_api_key:
        providers.append(
            SemanticScholarSearchProvider(
                base_url=settings.semantic_scholar_api_url,
                api_key=settings.semantic_scholar_api_key,
                timeout_seconds=settings.http_timeout_seconds,
                retry_attempts=settings.search_retry_attempts,
            )
        )
    else:
        skipped.append("semantic_scholar:api_key_missing")

    if settings.web_search_provider == "tavily" and settings.tavily_api_key:
        providers.append(
            TavilySearchProvider(
                api_key=settings.tavily_api_key,
                api_url=settings.tavily_api_url,
                timeout_seconds=settings.http_timeout_seconds,
                retry_attempts=settings.search_retry_attempts,
            )
        )
    else:
        skipped.append(f"{settings.web_search_provider}:api_key_missing")

    return providers, skipped


def _matches_existing_source(existing: Source, candidate: SearchResult) -> bool:
    if existing.doi and candidate.doi and existing.doi == candidate.doi:
        return True
    if existing.arxiv_id and candidate.arxiv_id and existing.arxiv_id == candidate.arxiv_id:
        return True
    if (
        existing.semantic_scholar_id
        and candidate.semantic_scholar_id
        and existing.semantic_scholar_id == candidate.semantic_scholar_id
    ):
        return True
    if existing.canonical_url == candidate.canonical_url:
        return True
    return titles_match_conservatively(
        existing.title,
        list(existing.authors or []),
        candidate.title,
        candidate.authors,
    )


def _merge_into_existing_source(existing: Source, candidate: SearchResult) -> None:
    metadata = dict(existing.provider_metadata or {})
    providers_map = dict(metadata.get("providers") or {})
    incoming_providers = candidate.raw_metadata.get("providers") or {}
    if isinstance(incoming_providers, dict):
        providers_map.update(incoming_providers)
    metadata["providers"] = providers_map

    existing.provider_metadata = metadata
    existing.doi = existing.doi or candidate.doi
    existing.arxiv_id = existing.arxiv_id or candidate.arxiv_id
    existing.semantic_scholar_id = existing.semantic_scholar_id or candidate.semantic_scholar_id
    existing.publication_date = existing.publication_date or candidate.publication_date
    existing.venue = existing.venue or candidate.venue
    if not existing.abstract or (
        candidate.abstract and len(candidate.abstract) > len(existing.abstract)
    ):
        existing.abstract = candidate.abstract
    if len(candidate.authors) > len(list(existing.authors or [])):
        existing.authors = list(candidate.authors)
    existing.access_status = choose_higher_access_status(
        existing.access_status, candidate.access_status
    )


async def _execute_single_query(
    *,
    provider: SearchProvider,
    sub_question_id: UUID | None,
    query: str,
    limit: int,
    global_sem: asyncio.Semaphore,
    provider_sem: asyncio.Semaphore,
) -> SearchTaskOutcome:
    started_at = datetime.now(UTC)
    t0 = time.perf_counter()

    async with global_sem, provider_sem:
        try:
            results = await provider.search(query, limit=limit)
            duration_ms = round((time.perf_counter() - t0) * 1000)
            return SearchTaskOutcome(
                sub_question_id=sub_question_id,
                provider=provider.name,
                query=query,
                status=SearchRunStatus.COMPLETED,
                results=results,
                duration_ms=duration_ms,
                started_at=started_at,
                completed_at=datetime.now(UTC),
            )
        except ProviderError as exc:
            duration_ms = round((time.perf_counter() - t0) * 1000)
            logger.warning(
                "search.provider_failed",
                extra={
                    "provider": provider.name,
                    "error_code": exc.code,
                    "rate_limited": exc.is_rate_limited,
                },
            )
            return SearchTaskOutcome(
                sub_question_id=sub_question_id,
                provider=provider.name,
                query=query,
                status=(
                    SearchRunStatus.RATE_LIMITED
                    if exc.is_rate_limited
                    else SearchRunStatus.FAILED
                ),
                duration_ms=duration_ms,
                error_code=exc.code,
                error_summary=exc.message,
                started_at=started_at,
                completed_at=datetime.now(UTC),
            )
        except Exception as exc:
            duration_ms = round((time.perf_counter() - t0) * 1000)
            logger.warning(
                "search.provider_unexpected_error",
                extra={"provider": provider.name, "error_type": type(exc).__name__},
            )
            return SearchTaskOutcome(
                sub_question_id=sub_question_id,
                provider=provider.name,
                query=query,
                status=SearchRunStatus.FAILED,
                duration_ms=duration_ms,
                error_code="unexpected_error",
                error_summary="Provider search failed unexpectedly.",
                started_at=started_at,
                completed_at=datetime.now(UTC),
            )


async def run_search_round(
    db: AsyncSession,
    *,
    session_id: UUID,
    providers: list[SearchProvider],
    skipped_providers: list[str] | None = None,
    round_number: int = 0,
    targeted_queries: list[tuple[UUID | None, str]] | None = None,
    settings: Settings,
) -> SearchRoundSummary:
    """Execute one bounded concurrent search round and persist runs + deduplicated sources."""
    if not (0 <= round_number <= MAX_GAP_SEARCH_ROUNDS):
        raise ValidationAppError(
            message=f"round_number must be between 0 and {MAX_GAP_SEARCH_ROUNDS}.",
            code="invalid_search_round",
        )

    session = await get_session(db, session_id)
    if session.status in {
        SessionStatus.DRAFT,
        SessionStatus.PLANNING,
        SessionStatus.AWAITING_APPROVAL,
    }:
        raise ConflictError(
            message="The research plan must be approved before searching.",
            code="plan_not_approved",
        )

    # Load approved plan sub-questions when running initial round 0.
    allowed_categories = set(session.scope_config.get("source_types") or ["academic", "web"])
    active_providers = [p for p in providers if p.source_category in allowed_categories]
    skipped = list(skipped_providers or [])

    query_pairs: list[tuple[UUID | None, str]] = []
    if targeted_queries is not None:
        query_pairs = list(targeted_queries)
    else:
        plan_stmt = (
            select(ResearchPlan)
            .options(selectinload(ResearchPlan.sub_questions))
            .where(ResearchPlan.session_id == session_id, ResearchPlan.approved_at.is_not(None))
            .order_by(ResearchPlan.version.desc())
            .limit(1)
        )
        approved_plan = (await db.execute(plan_stmt)).scalar_one_or_none()
        if approved_plan is None:
            raise ConflictError(
                message="No approved research plan exists for this session.",
                code="plan_not_approved",
            )
        sub_questions: list[SubQuestion] = sorted(
            approved_plan.sub_questions, key=lambda sq: sq.display_order
        )
        for sq in sub_questions:
            for q in (sq.search_queries or [])[: settings.search_max_queries_per_sub_question]:
                cleaned = " ".join(str(q).split())
                if cleaned:
                    query_pairs.append((sq.id, cleaned))

    await publish_event(
        db,
        session_id=session_id,
        event_type=EventType.SEARCH_STARTED,
        payload={
            "round_number": round_number,
            "providers": [p.name for p in active_providers],
            "skipped_providers": skipped,
            "query_count": len(query_pairs) * len(active_providers),
        },
    )
    await db.flush()

    global_sem = asyncio.Semaphore(settings.provider_max_concurrency)
    provider_sems = {p.name: asyncio.Semaphore(p.max_concurrency) for p in active_providers}
    per_query_limit = min(
        settings.max_sources_per_sub_question,
        int(session.scope_config.get("max_sources") or settings.max_sources_per_session),
    )

    coros = [
        _execute_single_query(
            provider=provider,
            sub_question_id=sq_id,
            query=query,
            limit=per_query_limit,
            global_sem=global_sem,
            provider_sem=provider_sems[provider.name],
        )
        for sq_id, query in query_pairs
        for provider in active_providers
    ]
    outcomes: list[SearchTaskOutcome] = await asyncio.gather(*coros) if coros else []

    raw_results: list[SearchResult] = []
    succeeded = 0
    failed = 0
    for outcome in outcomes:
        db.add(
            SearchRun(
                session_id=session_id,
                sub_question_id=outcome.sub_question_id,
                provider=outcome.provider,
                query=outcome.query,
                round_number=round_number,
                status=outcome.status,
                result_count=len(outcome.results),
                duration_ms=outcome.duration_ms,
                error_code=outcome.error_code,
                error_summary=outcome.error_summary,
                started_at=outcome.started_at,
                completed_at=outcome.completed_at,
            )
        )
        if outcome.status == SearchRunStatus.COMPLETED:
            succeeded += 1
            raw_results.extend(outcome.results)
        else:
            failed += 1

    deduped = deduplicate_results(raw_results)

    existing_stmt = select(Source).where(Source.session_id == session_id)
    existing_sources = list((await db.execute(existing_stmt)).scalars().all())
    session_cap = min(
        settings.max_sources_per_session,
        int(session.scope_config.get("max_sources") or settings.max_sources_per_session),
    )

    added_sources = 0
    updated_sources = 0
    persisted_sources: list[Source] = []

    for candidate in deduped:
        matched = next(
            (src for src in existing_sources if _matches_existing_source(src, candidate)),
            None,
        )
        if matched is not None:
            _merge_into_existing_source(matched, candidate)
            updated_sources += 1
            continue

        if len(existing_sources) >= session_cap:
            break

        source = Source(
            session_id=session_id,
            title=candidate.title,
            authors=list(candidate.authors),
            abstract=candidate.abstract,
            publication_date=candidate.publication_date,
            venue=candidate.venue,
            doi=candidate.doi,
            arxiv_id=candidate.arxiv_id,
            semantic_scholar_id=candidate.semantic_scholar_id,
            canonical_url=candidate.canonical_url,
            source_type=candidate.source_type,
            access_status=candidate.access_status,
            provider_metadata=dict(candidate.raw_metadata),
        )
        db.add(source)
        await db.flush()
        existing_sources.append(source)
        persisted_sources.append(source)
        added_sources += 1

        await publish_event(
            db,
            session_id=session_id,
            event_type=EventType.SOURCE_ADDED,
            payload={
                "source_id": str(source.id),
                "title": source.title[:160],
                "access_status": source.access_status.value,
                "providers": sorted(
                    list((source.provider_metadata or {}).get("providers", {}).keys())
                ),
            },
        )

    await publish_event(
        db,
        session_id=session_id,
        event_type=EventType.SEARCH_COMPLETED,
        payload={
            "round_number": round_number,
            "total_queries": len(outcomes),
            "succeeded_queries": succeeded,
            "failed_queries": failed,
            "added_sources": added_sources,
            "updated_sources": updated_sources,
            "skipped_providers": skipped,
        },
    )
    await db.commit()

    return SearchRoundSummary(
        round_number=round_number,
        total_queries=len(outcomes),
        succeeded_queries=succeeded,
        failed_queries=failed,
        skipped_providers=skipped,
        added_sources=added_sources,
        updated_sources=updated_sources,
        sources=persisted_sources,
    )


async def list_session_sources(
    db: AsyncSession,
    *,
    session_id: UUID,
    access_status: str | None = None,
    source_type: str | None = None,
) -> list[Source]:
    """List normalized sources for a session with optional access/type filters."""
    await get_session(db, session_id)
    stmt = select(Source).where(Source.session_id == session_id)
    if access_status:
        stmt = stmt.where(Source.access_status == access_status)
    if source_type:
        stmt = stmt.where(Source.source_type == source_type)
    stmt = stmt.order_by(Source.created_at.asc())
    return list((await db.execute(stmt)).scalars().all())


async def list_session_search_runs(
    db: AsyncSession,
    *,
    session_id: UUID,
) -> list[SearchRun]:
    """Return recorded provider search runs for a session ordered chronologically."""
    await get_session(db, session_id)
    stmt = (
        select(SearchRun)
        .where(SearchRun.session_id == session_id)
        .order_by(SearchRun.round_number.asc(), SearchRun.created_at.asc())
    )
    return list((await db.execute(stmt)).scalars().all())


def extract_provider_names(provider_metadata: dict[str, Any] | None) -> list[str]:
    """Return sorted provider identifiers preserved on a Source record."""
    if not isinstance(provider_metadata, dict):
        return []
    providers = provider_metadata.get("providers")
    if not isinstance(providers, dict):
        return []
    return sorted(str(name) for name in providers.keys())
