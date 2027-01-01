"""Live background research pipeline connecting all Phase 4–9 services.

Parallelizes pure HTTP/LLM work (document fetch/parse, embeddings, claim extraction,
claim verification) via bounded semaphores while keeping all SQLAlchemy writes on a
single AsyncSession to avoid cross-task session conflicts and event sequence races.
"""

import asyncio
import contextlib
import json
import logging
from typing import Any
from uuid import UUID

import httpx
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import Settings
from app.core.enums import (
    AggregateClaimStatus,
    EventType,
    EvidenceRelation,
    PassageType,
    SourceAccessStatus,
)
from app.core.errors import RateLimitError, ServiceUnavailableError
from app.core.security import _default_dns_resolver
from app.db.models.evidence import Claim, ClaimEvidence, Source, SourcePassage
from app.db.models.session import ResearchPlan, ResearchSession
from app.db.session import DatabaseManager
from app.prompts.claim_extraction import (
    CLAIM_EXTRACTION_PROMPT_VERSION,
    PassagePromptItem,
)
from app.prompts.verification import (
    VERIFICATION_PROMPT_VERSION,
    VERIFICATION_SYSTEM_PROMPT,
    build_verification_user_prompt,
)
from app.providers.llm import build_llm_provider
from app.schemas.evidence import VerificationVerdictDraft
from app.services.chunking import (
    DEFAULT_MAX_CHUNK_CHARS,
    PassageChunk,
    build_abstract_chunk,
)
from app.services.claim_extraction import (
    _augment_source_qualifications,
    _deduplicate_drafts,
    claims_are_conservatively_duplicate,
    extract_claims_batch,
)
from app.services.document_fetch import fetch_document
from app.services.embeddings import build_embedding_provider, cosine_similarity
from app.services.event_publisher import publish_event
from app.services.gap_search import run_bounded_gap_search
from app.services.parsing import ParsingError
from app.services.report_generation import generate_and_persist_report
from app.services.retrieval import (
    _candidate_fetch_urls,
    _chunks_from_bytes,
    _keyword_score,
    _tokenize,
    ingest_source_passages,
)
from app.services.search import build_configured_search_providers, run_search_round
from app.services.verification import (
    _extract_json_object,
    compute_aggregate_status,
    validate_exact_quote,
)
from app.services.workflow import WorkflowStageHooks, run_research_workflow

logger = logging.getLogger("app.services.live_pipeline")

_LIVE_MAX_SOURCES = 8
_LIVE_MAX_PASSAGES_PER_SOURCE = 8
_LIVE_TOP_K_PER_SUB_QUESTION = 6
_FETCH_CONCURRENCY = 4
_LLM_CONCURRENCY = 5


def _source_priority(src: Source) -> int:
    """Prefer full-text accessible sources, then abstract-only, then metadata-only."""
    if src.access_status == SourceAccessStatus.FULL_TEXT_ACCESSIBLE:
        return 0
    if src.abstract:
        return 1
    if src.access_status == SourceAccessStatus.ABSTRACT_ONLY:
        return 2
    return 3


async def _fetch_and_chunk_source(
    source: Source,
    *,
    settings: Settings,
    http_client: httpx.AsyncClient,
    semaphore: asyncio.Semaphore,
    max_passages: int,
) -> tuple[Source, list[PassageChunk], SourceAccessStatus, str | None]:
    """Pure network + parse step (no DB access) safe to execute concurrently."""
    chunks: list[PassageChunk] = []
    final_hash: str | None = None
    note: str | None = None
    new_access_status = source.access_status

    async with semaphore:
        for url in _candidate_fetch_urls(source):
            try:
                outcome = await fetch_document(
                    url,
                    timeout_seconds=min(settings.http_timeout_seconds, 12.0),
                    max_bytes=settings.max_fetch_bytes,
                    resolver=_default_dns_resolver,
                    client=http_client,
                )
            except Exception as exc:
                note = type(exc).__name__
                continue

            if outcome.status != "ok" or not outcome.data:
                note = outcome.error_message
                if outcome.status == "paywalled_or_restricted":
                    new_access_status = SourceAccessStatus.INACCESSIBLE
                continue

            try:
                parsed_chunks = _chunks_from_bytes(
                    outcome.content_type, outcome.data, DEFAULT_MAX_CHUNK_CHARS
                )
            except ParsingError as exc:
                note = str(exc)
                continue

            if parsed_chunks:
                chunks = parsed_chunks[:max_passages]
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
        else:
            new_access_status = (
                SourceAccessStatus.INACCESSIBLE
                if note and "restricted" in note.lower()
                else SourceAccessStatus.METADATA_ONLY
            )

    return source, chunks, new_access_status, final_hash


def _rank_passages_in_memory(
    passages: list[SourcePassage],
    *,
    query: str,
    query_embedding: list[float] | None,
    active_model: str | None,
    active_dim: int | None,
    top_k: int,
) -> list[SourcePassage]:
    """Rank session passages in memory without extra DB round-trips."""
    query_tokens = _tokenize(query)
    scored: list[tuple[float, SourcePassage]] = []
    seen_hashes: set[str] = set()

    for passage in passages:
        dedupe_key = passage.content_hash or passage.text.strip().lower()
        if dedupe_key in seen_hashes:
            continue
        seen_hashes.add(dedupe_key)

        kw_score = _keyword_score(query_tokens, passage.text)
        sem_score: float | None = None
        if (
            query_embedding is not None
            and passage.embedding is not None
            and passage.embedding_model == active_model
            and passage.embedding_dimension == active_dim
            and len(passage.embedding) == active_dim
        ):
            raw_cos = cosine_similarity(query_embedding, list(passage.embedding))
            sem_score = max(0.0, min(1.0, (raw_cos + 1.0) / 2.0))

        combined = (0.7 * sem_score + 0.3 * kw_score) if sem_score is not None else kw_score
        scored.append((combined, passage))

    scored.sort(key=lambda item: item[0], reverse=True)
    return [p for _, p in scored[: max(1, top_k)]]


def build_live_stage_hooks(settings: Settings) -> WorkflowStageHooks:
    """Assemble real async stage hooks with bounded concurrency for fast live execution."""
    llm_provider = build_llm_provider(settings)
    embedding_provider = build_embedding_provider(settings)
    search_providers, skipped_providers = build_configured_search_providers(settings)
    gap_summary_holder: dict[str, object] = {"summary": None}

    async def _search(db: AsyncSession, session: ResearchSession) -> None:
        existing_sources = (
            await db.execute(
                select(func.count()).select_from(Source).where(Source.session_id == session.id)
            )
        ).scalar_one()
        if existing_sources > 0:
            logger.info(
                "pipeline.search_skipped_existing_sources",
                extra={"session_id": str(session.id), "source_count": existing_sources},
            )
            return
        await run_search_round(
            db,
            session_id=session.id,
            providers=search_providers,
            skipped_providers=skipped_providers,
            round_number=0,
            settings=settings,
        )

    async def _extract(db: AsyncSession, session: ResearchSession) -> None:
        existing_source_ids = set(
            (
                await db.execute(
                    select(SourcePassage.source_id)
                    .where(SourcePassage.session_id == session.id)
                    .distinct()
                )
            )
            .scalars()
            .all()
        )
        all_sources = list(
            (await db.execute(select(Source).where(Source.session_id == session.id)))
            .scalars()
            .all()
        )
        source_by_id = {s.id: s for s in all_sources}

        remaining_slots = max(0, _LIVE_MAX_SOURCES - len(existing_source_ids))
        if remaining_slots > 0:
            candidates = sorted(
                (s for s in all_sources if s.id not in existing_source_ids),
                key=_source_priority,
            )[:remaining_slots]

            fetch_sem = asyncio.Semaphore(_FETCH_CONCURRENCY)
            async with httpx.AsyncClient(follow_redirects=True) as http_client:
                fetched = await asyncio.gather(
                    *(
                        _fetch_and_chunk_source(
                            src,
                            settings=settings,
                            http_client=http_client,
                            semaphore=fetch_sem,
                            max_passages=_LIVE_MAX_PASSAGES_PER_SOURCE,
                        )
                        for src in candidates
                    )
                )

            existing_hashes = set(
                (
                    await db.execute(
                        select(SourcePassage.content_hash).where(
                            SourcePassage.session_id == session.id
                        )
                    )
                )
                .scalars()
                .all()
            )

            pending_rows: list[tuple[Source, PassageChunk]] = []
            for src, chunks, new_access_status, final_hash in fetched:
                src.access_status = new_access_status
                if final_hash:
                    src.content_hash = final_hash
                for chunk in chunks:
                    if chunk.content_hash in existing_hashes:
                        continue
                    existing_hashes.add(chunk.content_hash)
                    pending_rows.append((src, chunk))

            vectors: list[list[float]] | None = None
            emb_model: str | None = None
            emb_dim: int | None = None
            if embedding_provider is not None and pending_rows:
                try:
                    # Single batched call (chunked at 50 items max for Gemini API safety).
                    all_texts = [c.text for _, c in pending_rows]
                    all_vecs: list[list[float]] = []
                    for i in range(0, len(all_texts), 50):
                        all_vecs.extend(await embedding_provider.embed_texts(all_texts[i : i + 50]))
                    vectors = all_vecs
                    emb_model = embedding_provider.model_name
                    emb_dim = embedding_provider.dimension
                except (RateLimitError, ServiceUnavailableError) as exc:
                    logger.warning(
                        "pipeline.batch_embedding_fallback_keyword_only",
                        extra={"error_type": type(exc).__name__},
                    )
                    vectors = None

            counts_by_source: dict[UUID, tuple[SourceAccessStatus, int]] = {}
            for idx, (src, chunk) in enumerate(pending_rows):
                db.add(
                    SourcePassage(
                        session_id=session.id,
                        source_id=src.id,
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
                )
                prev_status, prev_count = counts_by_source.get(
                    src.id, (src.access_status, 0)
                )
                counts_by_source[src.id] = (prev_status, prev_count + 1)

            await db.flush()
            for sid, (access_status, count) in counts_by_source.items():
                await publish_event(
                    db,
                    session_id=session.id,
                    event_type=EventType.PASSAGE_EXTRACTED,
                    payload={
                        "source_id": str(sid),
                        "passage_count": count,
                        "access_status": access_status.value,
                    },
                )
            await db.commit()

        plan = (
            await db.execute(
                select(ResearchPlan)
                .options(selectinload(ResearchPlan.sub_questions))
                .where(
                    ResearchPlan.session_id == session.id,
                    ResearchPlan.approved_at.is_not(None),
                )
                .order_by(ResearchPlan.version.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        sub_questions = sorted(plan.sub_questions, key=lambda sq: sq.display_order) if plan else []
        if not sub_questions:
            return

        passages = list(
            (await db.execute(select(SourcePassage).where(SourcePassage.session_id == session.id)))
            .scalars()
            .all()
        )
        if not passages:
            return
        passage_map = {
            p.id: (p, source_by_id[p.source_id])
            for p in passages
            if p.source_id in source_by_id
        }

        query_embeddings: list[list[float] | None] = [None] * len(sub_questions)
        active_model: str | None = None
        active_dim: int | None = None
        if embedding_provider is not None:
            try:
                vecs = await embedding_provider.embed_texts([sq.question for sq in sub_questions])
                query_embeddings = list(vecs)
                active_model = embedding_provider.model_name
                active_dim = embedding_provider.dimension
            except (RateLimitError, ServiceUnavailableError) as exc:
                logger.warning(
                    "pipeline.query_embedding_fallback_keyword_only",
                    extra={"error_type": type(exc).__name__},
                )

        # Run claim extraction LLM calls concurrently across sub-questions.
        llm_sem = asyncio.Semaphore(_LLM_CONCURRENCY)

        async def _extract_for_sq(idx: int, sq: Any) -> tuple[Any, list[Any], str]:
            ranked = _rank_passages_in_memory(
                passages,
                query=sq.question,
                query_embedding=query_embeddings[idx],
                active_model=active_model,
                active_dim=active_dim,
                top_k=_LIVE_TOP_K_PER_SUB_QUESTION,
            )
            prompt_items = [
                PassagePromptItem(
                    passage_id=p.id,
                    source_title=source_by_id[p.source_id].title,
                    source_type=source_by_id[p.source_id].source_type,
                    access_status=source_by_id[p.source_id].access_status,
                    passage_type=p.passage_type,
                    text=p.text,
                )
                for p in ranked
                if p.source_id in source_by_id
            ]
            if not prompt_items:
                return sq, [], llm_provider.model_name
            async with llm_sem:
                batch, model_name = await extract_claims_batch(
                    sub_question_text=sq.question,
                    passages=prompt_items,
                    llm_provider=llm_provider,
                )
            return sq, _deduplicate_drafts(batch.claims), model_name

        extraction_results = await asyncio.gather(
            *(_extract_for_sq(idx, sq) for idx, sq in enumerate(sub_questions))
        )

        # Persist all extracted claims cleanly on the single DB session.
        existing_claims = list(
            (
                await db.execute(
                    select(Claim)
                    .options(selectinload(Claim.evidence_links))
                    .where(Claim.session_id == session.id)
                )
            )
            .scalars()
            .all()
        )

        created_claims = 0
        for sq, drafts, model_name in extraction_results:
            for draft in drafts:
                referenced = [passage_map[pid] for pid in draft.passage_ids if pid in passage_map]
                qualifications = _augment_source_qualifications(draft.qualifications, referenced)

                matched = next(
                    (
                        c
                        for c in existing_claims
                        if claims_are_conservatively_duplicate(
                            c.claim_text,
                            c.claim_type,
                            list(c.qualifications or []),
                            draft.claim_text,
                            draft.claim_type,
                            qualifications,
                        )
                    ),
                    None,
                )
                if matched is not None:
                    existing_pids = {link.passage_id for link in matched.evidence_links}
                    for pid in draft.passage_ids:
                        if pid in existing_pids:
                            continue
                        link = ClaimEvidence(
                            session_id=session.id,
                            claim_id=matched.id,
                            passage_id=pid,
                            relation=EvidenceRelation.UNCLEAR,
                            rationale=(
                            "Pending verification. Extraction note: "
                            f"{draft.extraction_rationale}"
                        ),
                            model_name=model_name,
                            prompt_version=CLAIM_EXTRACTION_PROMPT_VERSION,
                        )
                        db.add(link)
                        matched.evidence_links.append(link)
                    continue

                claim = Claim(
                    session_id=session.id,
                    sub_question_id=sq.id,
                    claim_text=draft.claim_text,
                    claim_type=draft.claim_type,
                    aggregate_status=AggregateClaimStatus.NEEDS_REVIEW,
                    qualifications=qualifications,
                    extraction_model=model_name,
                    extraction_prompt_version=CLAIM_EXTRACTION_PROMPT_VERSION,
                )
                db.add(claim)
                await db.flush()
                claim_links: list[ClaimEvidence] = []
                for pid in draft.passage_ids:
                    link = ClaimEvidence(
                        session_id=session.id,
                        claim_id=claim.id,
                        passage_id=pid,
                        relation=EvidenceRelation.UNCLEAR,
                        rationale=(
                            "Pending verification. Extraction note: "
                            f"{draft.extraction_rationale}"
                        ),
                        model_name=model_name,
                        prompt_version=CLAIM_EXTRACTION_PROMPT_VERSION,
                    )
                    db.add(link)
                    claim_links.append(link)
                claim.evidence_links = claim_links
                existing_claims.append(claim)
                created_claims += 1

        if created_claims > 0:
            await publish_event(
                db,
                session_id=session.id,
                event_type=EventType.CLAIM_EXTRACTED,
                payload={"created_count": created_claims},
            )
        await db.commit()

    async def _verify(db: AsyncSession, session: ResearchSession) -> None:
        claims = list(
            (
                await db.execute(
                    select(Claim)
                    .options(selectinload(Claim.evidence_links))
                    .where(Claim.session_id == session.id)
                )
            )
            .scalars()
            .all()
        )
        if not claims:
            return

        passage_rows = (
            await db.execute(
                select(SourcePassage, Source)
                .join(Source, SourcePassage.source_id == Source.id)
                .where(SourcePassage.session_id == session.id)
            )
        ).all()
        passage_map = {p.id: (p, s) for p, s in passage_rows}

        schema = VerificationVerdictDraft.model_json_schema()
        llm_sem = asyncio.Semaphore(_LLM_CONCURRENCY)

        work_items: list[tuple[Claim, SourcePassage, Source]] = []
        for claim in claims:
            seen_pids: set[UUID] = set()
            for link in claim.evidence_links:
                if link.passage_id in seen_pids or link.passage_id not in passage_map:
                    continue
                seen_pids.add(link.passage_id)
                passage, source = passage_map[link.passage_id]
                work_items.append((claim, passage, source))

        async def _verify_pair(
            claim: Claim, passage: SourcePassage, source: Source
        ) -> tuple[Claim, SourcePassage, EvidenceRelation, str, str | None, str, bool]:
            async with llm_sem:
                try:
                    response = await llm_provider.generate_json(
                        system_prompt=VERIFICATION_SYSTEM_PROMPT,
                        user_prompt=build_verification_user_prompt(
                            claim_text=claim.claim_text,
                            claim_type=claim.claim_type.value,
                            qualifications=list(claim.qualifications or []),
                            passage_id=str(passage.id),
                            source_title=source.title,
                            source_type=source.source_type.value,
                            access_status=source.access_status.value,
                            passage_type=passage.passage_type.value,
                            passage_text=passage.text,
                        ),
                        json_schema=schema,
                        temperature=0.0,
                    )
                    parsed = json.loads(_extract_json_object(response.text))
                    verdict = VerificationVerdictDraft.model_validate(parsed)
                    validated_quote, _matched = validate_exact_quote(
                        verdict.exact_quote, passage.text
                    )
                    rationale = verdict.rationale
                    if (
                        passage.passage_type == PassageType.ABSTRACT
                        or source.access_status == SourceAccessStatus.ABSTRACT_ONLY
                    ) and "abstract" not in rationale.lower():
                        rationale = f"{rationale} (Abstract only — full paper was not checked.)"
                    return (
                        claim,
                        passage,
                        verdict.relation,
                        rationale,
                        validated_quote,
                        response.model_name,
                        False,
                    )
                except (json.JSONDecodeError, ValidationError, Exception) as exc:
                    logger.warning(
                        "verification.passage_failed",
                        extra={
                            "claim_id": str(claim.id),
                            "passage_id": str(passage.id),
                            "error_type": type(exc).__name__,
                        },
                    )
                    return (
                        claim,
                        passage,
                        EvidenceRelation.UNCLEAR,
                        "Verifier call failed or returned invalid output; marked for review.",
                        None,
                        llm_provider.model_name,
                        True,
                    )

        outcomes = await asyncio.gather(
            *(_verify_pair(c, p, s) for c, p, s in work_items)
        )

        # Write all verdicts and aggregate statuses in one fast commit.
        relations_by_claim: dict[UUID, list[EvidenceRelation]] = {c.id: [] for c in claims}
        failed_by_claim: dict[UUID, int] = {c.id: 0 for c in claims}
        verified_by_claim: dict[UUID, int] = {c.id: 0 for c in claims}

        for claim, passage, relation, rationale, quote, model_name, failed in outcomes:
            db.add(
                ClaimEvidence(
                    session_id=claim.session_id,
                    claim_id=claim.id,
                    passage_id=passage.id,
                    relation=relation,
                    rationale=rationale,
                    evidence_span=quote,
                    model_name=model_name,
                    prompt_version=VERIFICATION_PROMPT_VERSION,
                )
            )
            if failed:
                failed_by_claim[claim.id] += 1
            else:
                relations_by_claim[claim.id].append(relation)
                verified_by_claim[claim.id] += 1

        await db.flush()
        for claim in claims:
            agg_status, agg_rationale = compute_aggregate_status(
                relations_by_claim[claim.id],
                verification_failed=failed_by_claim[claim.id] > 0,
            )
            claim.aggregate_status = agg_status
            claim.verification_rationale = agg_rationale
            await publish_event(
                db,
                session_id=claim.session_id,
                event_type=EventType.CLAIM_VERIFIED,
                payload={
                    "claim_id": str(claim.id),
                    "aggregate_status": agg_status.value,
                    "verified_passages": verified_by_claim[claim.id],
                    "failed_passages": failed_by_claim[claim.id],
                },
            )
        await db.commit()

    async def _gap_search(db: AsyncSession, session: ResearchSession) -> None:
        # Skip redundant gap searches when every sub-question already has at least one claim.
        plan = (
            await db.execute(
                select(ResearchPlan)
                .options(selectinload(ResearchPlan.sub_questions))
                .where(
                    ResearchPlan.session_id == session.id,
                    ResearchPlan.approved_at.is_not(None),
                )
                .order_by(ResearchPlan.version.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        claims = list(
            (await db.execute(select(Claim).where(Claim.session_id == session.id)))
            .scalars()
            .all()
        )
        sq_ids = {sq.id for sq in plan.sub_questions} if plan else set()
        covered_sq_ids = {c.sub_question_id for c in claims if c.sub_question_id is not None}
        if sq_ids and sq_ids.issubset(covered_sq_ids) and len(claims) >= len(sq_ids):
            logger.info(
                "pipeline.gap_search_skipped_covered",
                extra={"session_id": str(session.id), "claim_count": len(claims)},
            )
            return

        configured_max = int(
            (session.scope_config or {}).get("max_gap_search_rounds")
            or settings.max_gap_search_rounds
        )
        max_rounds = min(configured_max, 1)

        async def _execute_round(round_num: int, queries: list[str]) -> tuple[int, int]:
            summary = await run_search_round(
                db,
                session_id=session.id,
                providers=search_providers,
                skipped_providers=skipped_providers,
                round_number=round_num,
                targeted_queries=[(None, q) for q in queries[:3]],
                settings=settings,
            )
            new_passages = 0
            for src in summary.sources[:3]:
                try:
                    ing = await ingest_source_passages(
                        db,
                        source=src,
                        settings=settings,
                        embedding_provider=embedding_provider,
                        max_passages_per_source=6,
                    )
                    new_passages += ing.passage_count
                except Exception as exc:
                    logger.warning(
                        "pipeline.gap_ingest_failed",
                        extra={"source_id": str(src.id), "error_type": type(exc).__name__},
                    )
            return summary.added_sources, new_passages

        gap_summary_holder["summary"] = await run_bounded_gap_search(
            db,
            session_id=session.id,
            max_rounds=max_rounds,
            round_executor=_execute_round,
            re_detect_after_round=False,
        )

    async def _generate_report(db: AsyncSession, session: ResearchSession) -> None:
        gap_summary = gap_summary_holder.get("summary")
        await generate_and_persist_report(
            db,
            session_id=session.id,
            gap_summary=gap_summary,  # type: ignore[arg-type]
            model_name=llm_provider.model_name,
        )

    return WorkflowStageHooks(
        search=_search,
        extract=_extract,
        verify=_verify,
        gap_search=_gap_search,
        generate_report=_generate_report,
    )


async def run_live_workflow_in_background(
    *,
    session_id: UUID,
    manager: DatabaseManager,
    settings: Settings,
) -> None:
    """Open a fresh async DB session and execute the bounded research pipeline."""
    if not manager.is_configured:
        logger.warning("pipeline.skipped_unconfigured_db", extra={"session_id": str(session_id)})
        return

    try:
        hooks = build_live_stage_hooks(settings)
    except Exception as exc:
        logger.exception(
            "pipeline.hook_init_failed",
            extra={"session_id": str(session_id), "error_type": type(exc).__name__},
        )
        return

    async with contextlib.aclosing(manager.session()) as session_gen:
        db = await session_gen.__anext__()
        await run_research_workflow(db, session_id=session_id, hooks=hooks)
