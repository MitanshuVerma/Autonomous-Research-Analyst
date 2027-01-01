"""Source ingestion into traceable passages and hybrid session-scoped retrieval."""

import logging
import re
from dataclasses import dataclass
from typing import Literal
from uuid import UUID

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.enums import EventType, PassageType, SourceAccessStatus
from app.core.errors import NotFoundError, RateLimitError, ServiceUnavailableError
from app.core.security import DNSResolver, _default_dns_resolver
from app.db.models.evidence import Source, SourcePassage
from app.services.chunking import (
    DEFAULT_MAX_CHUNK_CHARS,
    PassageChunk,
    build_abstract_chunk,
    chunk_parsed_blocks,
)
from app.services.document_fetch import fetch_document
from app.services.embeddings import EmbeddingProvider, cosine_similarity
from app.services.event_publisher import publish_event
from app.services.parsing import (
    ParsingError,
    parse_html_bytes,
    parse_pdf_bytes,
    parse_plain_text,
)
from app.services.sessions import get_session

logger = logging.getLogger("app.services.retrieval")

_TOKEN_RE = re.compile(r"[a-z0-9]{2,}")
_STOPWORDS = frozenset(
    {
        "the",
        "and",
        "for",
        "with",
        "from",
        "that",
        "this",
        "what",
        "when",
        "where",
        "which",
        "into",
        "about",
        "over",
        "under",
        "have",
        "has",
        "had",
        "are",
        "was",
        "were",
        "how",
        "does",
        "can",
    }
)


@dataclass(frozen=True, slots=True)
class IngestionSummary:
    """Result of ingesting one source into stored SourcePassage records."""

    source_id: UUID
    access_status: SourceAccessStatus
    passage_count: int
    used_fallback: bool
    note: str | None = None


@dataclass(frozen=True, slots=True)
class RetrievedPassage:
    """Retrieved passage ranked for relevance (NOT verification of claim support)."""

    passage_id: UUID
    source_id: UUID
    passage_type: PassageType
    text: str
    page_number: int | None
    section_title: str | None
    paragraph_index: int | None
    start_offset: int | None
    end_offset: int | None
    semantic_score: float | None
    keyword_score: float
    combined_score: float
    retrieval_mode: Literal["hybrid", "keyword_only"]
    similarity_note: str = "Similarity ranks relevance; it does not verify claim support."


def _candidate_fetch_urls(source: Source) -> list[str]:
    urls: list[str] = []
    providers = (source.provider_metadata or {}).get("providers") or {}
    if isinstance(providers, dict):
        for meta in providers.values():
            if isinstance(meta, dict) and isinstance(meta.get("pdf_url"), str):
                urls.append(meta["pdf_url"])
    if source.canonical_url and source.canonical_url not in urls:
        urls.append(source.canonical_url)
    return urls


def _chunks_from_bytes(content_type: str | None, data: bytes, max_chars: int) -> list[PassageChunk]:
    if content_type == "application/pdf":
        blocks = parse_pdf_bytes(data)
    elif content_type in {"text/html", "application/xhtml+xml"}:
        blocks = parse_html_bytes(data)
    else:
        blocks = parse_plain_text(data.decode("utf-8", errors="replace"))
    return chunk_parsed_blocks(blocks, passage_type=PassageType.FULL_TEXT, max_chars=max_chars)


async def ingest_source_passages(
    db: AsyncSession,
    *,
    source: Source,
    settings: Settings,
    embedding_provider: EmbeddingProvider | None = None,
    max_chunk_chars: int = DEFAULT_MAX_CHUNK_CHARS,
    max_passages_per_source: int = 40,
    resolver: DNSResolver = _default_dns_resolver,
    http_client: httpx.AsyncClient | None = None,
) -> IngestionSummary:
    """Safely fetch, parse, chunk, embed, and store traceable passages for one Source."""
    chunks: list[PassageChunk] = []
    used_fallback = False
    note: str | None = None
    final_hash: str | None = None
    new_access_status = source.access_status

    for url in _candidate_fetch_urls(source):
        outcome = await fetch_document(
            url,
            timeout_seconds=settings.http_timeout_seconds,
            max_bytes=settings.max_fetch_bytes,
            resolver=resolver,
            client=http_client,
        )
        if outcome.status != "ok" or not outcome.data:
            note = outcome.error_message
            if outcome.status == "paywalled_or_restricted":
                new_access_status = SourceAccessStatus.INACCESSIBLE
            continue

        try:
            parsed_chunks = _chunks_from_bytes(outcome.content_type, outcome.data, max_chunk_chars)
        except ParsingError as exc:
            note = str(exc)
            continue

        if parsed_chunks:
            chunks = parsed_chunks[:max_passages_per_source]
            final_hash = outcome.content_hash
            new_access_status = SourceAccessStatus.FULL_TEXT_ACCESSIBLE
            break

    if not chunks:
        if source.abstract:
            abstract_chunk = build_abstract_chunk(source.abstract)
            if abstract_chunk is not None:
                chunks = [abstract_chunk]
                final_hash = abstract_chunk.content_hash
                new_access_status = SourceAccessStatus.ABSTRACT_ONLY
                used_fallback = True
                note = note or "Full text unavailable; stored provider abstract only."
        else:
            new_access_status = (
                SourceAccessStatus.INACCESSIBLE
                if note and "restricted" in note.lower()
                else SourceAccessStatus.METADATA_ONLY
            )

    existing_hashes = set(
        (
            await db.execute(
                select(SourcePassage.content_hash).where(SourcePassage.source_id == source.id)
            )
        )
        .scalars()
        .all()
    )
    new_chunks = [c for c in chunks if c.content_hash not in existing_hashes]

    vectors: list[list[float]] | None = None
    emb_model: str | None = None
    emb_dim: int | None = None
    if embedding_provider is not None and new_chunks:
        try:
            vectors = await embedding_provider.embed_texts([c.text for c in new_chunks])
            emb_model = embedding_provider.model_name
            emb_dim = embedding_provider.dimension
        except (RateLimitError, ServiceUnavailableError) as exc:
            logger.warning(
                "retrieval.embedding_fallback_keyword_only",
                extra={
                    "source_id": str(source.id),
                    "error_type": type(exc).__name__,
                },
            )
            vectors = None
            emb_model = None
            emb_dim = None

    added_count = 0
    for idx, chunk in enumerate(new_chunks):
        passage = SourcePassage(
            session_id=source.session_id,
            source_id=source.id,
            passage_type=chunk.passage_type,
            text=chunk.text,
            page_number=chunk.page_number,
            section_title=chunk.section_title,
            paragraph_index=chunk.paragraph_index,
            start_offset=chunk.start_offset,
            end_offset=chunk.end_offset,
            content_hash=chunk.content_hash,
            embedding=vectors[idx] if vectors is not None else None,
            embedding_model=emb_model if vectors is not None else None,
            embedding_dimension=emb_dim if vectors is not None else None,
        )
        db.add(passage)
        added_count += 1

    source.access_status = new_access_status
    if final_hash:
        source.content_hash = final_hash
    await db.flush()

    if added_count > 0:
        await publish_event(
            db,
            session_id=source.session_id,
            event_type=EventType.PASSAGE_EXTRACTED,
            payload={
                "source_id": str(source.id),
                "passage_count": added_count,
                "access_status": new_access_status.value,
                "used_fallback": used_fallback,
            },
        )
    await db.commit()

    return IngestionSummary(
        source_id=source.id,
        access_status=new_access_status,
        passage_count=added_count,
        used_fallback=used_fallback,
        note=note,
    )


def _tokenize(text: str) -> set[str]:
    return {tok for tok in _TOKEN_RE.findall(text.lower()) if tok not in _STOPWORDS}


def _keyword_score(query_tokens: set[str], passage_text: str) -> float:
    if not query_tokens:
        return 0.0
    passage_tokens = _tokenize(passage_text)
    if not passage_tokens:
        return 0.0
    return len(query_tokens & passage_tokens) / len(query_tokens)


async def retrieve_passages_for_query(
    db: AsyncSession,
    *,
    session_id: UUID,
    query: str,
    top_k: int = 8,
    embedding_provider: EmbeddingProvider | None = None,
) -> list[RetrievedPassage]:
    """Retrieve relevant, deduplicated session passages using hybrid or keyword ranking.

    Never mixes incompatible embedding models/dimensions silently.
    """
    await get_session(db, session_id)
    stmt = select(SourcePassage).where(SourcePassage.session_id == session_id)
    passages = list((await db.execute(stmt)).scalars().all())
    if not passages:
        return []

    query_embedding: list[float] | None = None
    active_model: str | None = None
    active_dim: int | None = None
    if embedding_provider is not None:
        try:
            query_embedding = (await embedding_provider.embed_texts([query]))[0]
            active_model = embedding_provider.model_name
            active_dim = embedding_provider.dimension
        except (RateLimitError, ServiceUnavailableError) as exc:
            logger.warning(
                "retrieval.query_embedding_fallback_keyword_only",
                extra={
                    "session_id": str(session_id),
                    "error_type": type(exc).__name__,
                },
            )

    query_tokens = _tokenize(query)
    scored: list[RetrievedPassage] = []
    seen_hashes: set[str] = set()

    for passage in passages:
        dedupe_key = passage.content_hash or passage.text.strip().lower()
        if dedupe_key in seen_hashes:
            continue
        seen_hashes.add(dedupe_key)

        kw_score = _keyword_score(query_tokens, passage.text)
        sem_score: float | None = None

        # Only compute vector similarity when embedding model & dimension match exactly.
        if (
            query_embedding is not None
            and passage.embedding is not None
            and passage.embedding_model == active_model
            and passage.embedding_dimension == active_dim
            and len(passage.embedding) == active_dim
        ):
            raw_cos = cosine_similarity(query_embedding, list(passage.embedding))
            sem_score = max(0.0, min(1.0, (raw_cos + 1.0) / 2.0))

        if sem_score is not None:
            combined = 0.7 * sem_score + 0.3 * kw_score
            mode: Literal["hybrid", "keyword_only"] = "hybrid"
        else:
            combined = kw_score
            mode = "keyword_only"

        scored.append(
            RetrievedPassage(
                passage_id=passage.id,
                source_id=passage.source_id,
                passage_type=passage.passage_type,
                text=passage.text,
                page_number=passage.page_number,
                section_title=passage.section_title,
                paragraph_index=passage.paragraph_index,
                start_offset=passage.start_offset,
                end_offset=passage.end_offset,
                semantic_score=round(sem_score, 4) if sem_score is not None else None,
                keyword_score=round(kw_score, 4),
                combined_score=round(combined, 4),
                retrieval_mode=mode,
            )
        )

    scored.sort(key=lambda item: item.combined_score, reverse=True)
    return scored[: max(1, top_k)]


async def list_source_passages(
    db: AsyncSession,
    *,
    session_id: UUID,
    source_id: UUID,
) -> list[SourcePassage]:
    """Return exact stored passages for one source, enforcing session isolation."""
    await get_session(db, session_id)
    source = (
        await db.execute(
            select(Source).where(Source.id == source_id, Source.session_id == session_id)
        )
    ).scalar_one_or_none()
    if source is None:
        raise NotFoundError(f"Source '{source_id}' was not found in session '{session_id}'.")

    stmt = (
        select(SourcePassage)
        .where(SourcePassage.session_id == session_id, SourcePassage.source_id == source_id)
        .order_by(
            SourcePassage.page_number.asc().nullslast(),
            SourcePassage.paragraph_index.asc().nullslast(),
            SourcePassage.created_at.asc(),
        )
    )
    return list((await db.execute(stmt)).scalars().all())
