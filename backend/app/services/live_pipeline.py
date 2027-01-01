"""Live background research pipeline connecting all Phase 4–9 services."""

import contextlib
import logging
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import Settings
from app.db.models.evidence import Claim, Source, SourcePassage
from app.db.models.session import ResearchPlan, ResearchSession
from app.db.session import DatabaseManager
from app.providers.llm import build_llm_provider
from app.services.claim_extraction import extract_and_persist_claims
from app.services.embeddings import build_embedding_provider
from app.services.gap_search import run_bounded_gap_search
from app.services.report_generation import generate_and_persist_report
from app.services.retrieval import ingest_source_passages, retrieve_passages_for_query
from app.services.search import build_configured_search_providers, run_search_round
from app.services.verification import verify_claim
from app.services.workflow import WorkflowStageHooks, run_research_workflow

logger = logging.getLogger("app.services.live_pipeline")


def build_live_stage_hooks(settings: Settings) -> WorkflowStageHooks:
    """Assemble real async stage hooks using configured providers and DB services."""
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
        sources = list(
            (await db.execute(select(Source).where(Source.session_id == session.id)))
            .scalars()
            .all()
        )
        ingested_total = len(existing_source_ids)
        max_live_sources = 15
        for src in sources:
            if src.id in existing_source_ids:
                continue
            if ingested_total >= max_live_sources:
                break
            try:
                summary = await ingest_source_passages(
                    db,
                    source=src,
                    settings=settings,
                    embedding_provider=embedding_provider,
                    max_passages_per_source=10,
                )
                if summary.passage_count > 0:
                    ingested_total += 1
            except Exception as exc:
                logger.warning(
                    "pipeline.source_ingest_failed",
                    extra={"source_id": str(src.id), "error_type": type(exc).__name__},
                )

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
        for sq in sub_questions:
            retrieved = await retrieve_passages_for_query(
                db,
                session_id=session.id,
                query=sq.question,
                top_k=8,
                embedding_provider=embedding_provider,
            )
            if not retrieved:
                continue
            await extract_and_persist_claims(
                db,
                session_id=session.id,
                sub_question_id=sq.id,
                sub_question_text=sq.question,
                passage_ids=[p.passage_id for p in retrieved],
                llm_provider=llm_provider,
            )

    async def _verify(db: AsyncSession, session: ResearchSession) -> None:
        claims = list(
            (await db.execute(select(Claim).where(Claim.session_id == session.id)))
            .scalars()
            .all()
        )
        for claim in claims:
            await verify_claim(
                db,
                claim_id=claim.id,
                session_id=session.id,
                llm_provider=llm_provider,
            )

    async def _gap_search(db: AsyncSession, session: ResearchSession) -> None:
        max_rounds = int(
            (session.scope_config or {}).get("max_gap_search_rounds")
            or settings.max_gap_search_rounds
        )

        async def _execute_round(round_num: int, queries: list[str]) -> tuple[int, int]:
            summary = await run_search_round(
                db,
                session_id=session.id,
                providers=search_providers,
                skipped_providers=skipped_providers,
                round_number=round_num,
                targeted_queries=[(None, q) for q in queries[:6]],
                settings=settings,
            )
            new_passages = 0
            for src in summary.sources[:6]:
                try:
                    ing = await ingest_source_passages(
                        db,
                        source=src,
                        settings=settings,
                        embedding_provider=embedding_provider,
                        max_passages_per_source=8,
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
