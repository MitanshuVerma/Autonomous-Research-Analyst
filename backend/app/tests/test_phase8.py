"""Phase 8 tests: gap detection, prioritization, duplicate suppression, 2-round cap, early stop."""

from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.enums import (
    AggregateClaimStatus,
    ClaimType,
    EventType,
    PassageType,
    SourceAccessStatus,
    SourceType,
)
from app.db.base import Base
from app.db.models import (
    Claim,
    ClaimEvidence,
    ResearchPlan,
    ResearchSession,
    SearchRun,
    Source,
    SourcePassage,
    SubQuestion,
)
from app.services.event_publisher import list_session_events
from app.services.gap_search import (
    detect_evidence_gaps,
    run_bounded_gap_search,
    suppress_duplicate_queries,
)


async def _make_db():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")

    @event.listens_for(engine.sync_engine, "connect")
    def _enable_fks(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    return factory, engine


def test_duplicate_query_suppression_is_case_and_whitespace_insensitive() -> None:
    seen = {"rag vs fine tuning"}
    unique = suppress_duplicate_queries(
        ["  RAG  vs   fine tuning  ", "RAG hallucination study", "rag hallucination study"],
        seen,
    )
    assert unique == ["RAG hallucination study"]


async def test_gap_detection_prioritizes_missing_and_unsupported_over_abstract_only() -> None:
    factory, engine = await _make_db()
    try:
        async with factory() as db:
            session = ResearchSession(research_question="RAG vs FT?", scope_config={})
            db.add(session)
            await db.flush()

            plan = ResearchPlan(session_id=session.id, version=1, plan_json={})
            db.add(plan)
            await db.flush()
            sq_empty = SubQuestion(
                plan_id=plan.id,
                question="What is the long-term TCO of RAG?",
                search_queries=["RAG TCO"],
                display_order=0,
            )
            db.add(sq_empty)
            await db.flush()

            src_abs = Source(
                session_id=session.id,
                title="Abstract Source",
                authors=[],
                canonical_url="https://arxiv.org/abs/2312.05934",
                source_type=SourceType.PREPRINT,
                access_status=SourceAccessStatus.ABSTRACT_ONLY,
            )
            db.add(src_abs)
            await db.flush()
            passage = SourcePassage(
                session_id=session.id,
                source_id=src_abs.id,
                passage_type=PassageType.ABSTRACT,
                text="RAG updates via external index.",
            )
            db.add(passage)
            await db.flush()

            claim_sup = Claim(
                session_id=session.id,
                claim_text="RAG updates via external index.",
                claim_type=ClaimType.FINDING,
                aggregate_status=AggregateClaimStatus.SUPPORTED,
            )
            claim_uns = Claim(
                session_id=session.id,
                claim_text="RAG cuts costs by exactly 47 percent.",
                claim_type=ClaimType.FINDING,
                aggregate_status=AggregateClaimStatus.UNSUPPORTED,
            )
            db.add_all([claim_sup, claim_uns])
            await db.flush()
            db.add(
                ClaimEvidence(
                    session_id=session.id,
                    claim_id=claim_sup.id,
                    passage_id=passage.id,
                    relation="supports",
                    rationale="Supported by abstract.",
                )
            )
            await db.commit()

            gaps = await detect_evidence_gaps(db, session_id=session.id)
            assert len(gaps) == 3
            assert gaps[0].priority == "high"
            assert gaps[-1].gap_type == "abstract_or_snippet_only"
    finally:
        await engine.dispose()


async def test_hard_two_round_cap_and_early_stop_on_zero_new_sources() -> None:
    factory, engine = await _make_db()
    try:
        async with factory() as db:
            session = ResearchSession(research_question="RAG vs FT?", scope_config={})
            db.add(session)
            await db.flush()
            plan = ResearchPlan(session_id=session.id, version=1, plan_json={})
            db.add(plan)
            await db.flush()
            db.add(
                SubQuestion(
                    plan_id=plan.id,
                    question="How do latency costs compare?",
                    search_queries=["RAG latency"],
                    display_order=0,
                )
            )
            db.add(
                SearchRun(
                    session_id=session.id,
                    provider="arxiv",
                    query="RAG latency",
                    round_number=0,
                    status="completed",
                    result_count=0,
                )
            )
            await db.commit()

            # Even if caller passes max_rounds=99, code MUST cap at 2.
            executed_rounds: list[int] = []

            async def _executor(round_num: int, queries: list[str]) -> tuple[int, int]:
                executed_rounds.append(round_num)
                assert queries
                return (1, 2) if round_num == 1 else (0, 0)

            summary = await run_bounded_gap_search(
                db,
                session_id=session.id,
                max_rounds=99,
                round_executor=_executor,
                re_detect_after_round=True,
            )
            assert summary.max_rounds == 2
            assert summary.ran is True
            assert summary.rounds_completed == 2
            assert executed_rounds == [1, 2]
            assert summary.stopped_early is True
            assert summary.stop_reason == "no_new_evidence"

            events = await list_session_events(db, session_id=session.id)
            assert [e.event_type for e in events] == [
                EventType.GAP_SEARCH_STARTED,
                EventType.GAP_SEARCH_COMPLETED,
                EventType.GAP_SEARCH_STARTED,
                EventType.GAP_SEARCH_COMPLETED,
            ]
    finally:
        await engine.dispose()
