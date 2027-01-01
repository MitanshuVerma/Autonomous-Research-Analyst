"""Evidence-gap detection and bounded follow-up search service (hard cap: 2 extra rounds)."""

import logging
from collections.abc import Awaitable, Callable, Sequence
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.enums import (
    MAX_GAP_SEARCH_ROUNDS,
    AggregateClaimStatus,
    EventType,
    PassageType,
    SourceAccessStatus,
)
from app.db.models.evidence import Claim, SearchRun, Source, SourcePassage
from app.db.models.session import ResearchPlan, SubQuestion
from app.schemas.gap import (
    EvidenceGapRecord,
    GapSearchRoundRecord,
    GapSearchSummary,
    GapStopReason,
)
from app.services.event_publisher import publish_event

logger = logging.getLogger("app.services.gap_search")

# Callback executed for one bounded follow-up round:
# accepts `(round_number, queries)` and returns `(new_sources_found, new_passages_found)`.
RoundExecutor = Callable[[int, list[str]], Awaitable[tuple[int, int]]]

_PRIORITY_RANK = {"high": 0, "medium": 1, "low": 2}


def _normalize_query(query: str) -> str:
    return " ".join(query.lower().split())


def suppress_duplicate_queries(
    candidate_queries: Sequence[str],
    seen_queries: set[str],
) -> list[str]:
    """Filter out already-executed or case-insensitively duplicate queries."""
    unique: list[str] = []
    for query in candidate_queries:
        cleaned = " ".join(query.split()).strip()
        if not cleaned:
            continue
        norm = _normalize_query(cleaned)
        if norm in seen_queries:
            continue
        seen_queries.add(norm)
        unique.append(cleaned)
    return unique


def _build_targeted_query(base_text: str, suffix: str) -> str:
    compact = " ".join(base_text.replace("?", "").split())
    words = compact.split()[:10]
    return f"{' '.join(words)} {suffix}".strip()


async def detect_evidence_gaps(
    db: AsyncSession,
    *,
    session_id: UUID,
    trigger_round: int = 0,
) -> list[EvidenceGapRecord]:
    """Inspect persisted plan, passages, claims, and evidence to detect material gaps."""
    plan = (
        await db.execute(
            select(ResearchPlan)
            .options(selectinload(ResearchPlan.sub_questions))
            .where(ResearchPlan.session_id == session_id)
            .order_by(ResearchPlan.version.desc())
        )
    ).scalars().first()
    sub_questions: list[SubQuestion] = list(plan.sub_questions) if plan else []

    claims = list(
        (
            await db.execute(
                select(Claim)
                .options(selectinload(Claim.evidence_links))
                .where(Claim.session_id == session_id)
            )
        )
        .scalars()
        .all()
    )

    passage_rows = (
        await db.execute(
            select(SourcePassage, Source)
            .join(Source, SourcePassage.source_id == Source.id)
            .where(SourcePassage.session_id == session_id)
        )
    ).all()
    passage_by_id = {passage.id: (passage, source) for passage, source in passage_rows}

    gaps: list[EvidenceGapRecord] = []
    counter = 1

    def _next_id() -> str:
        nonlocal counter
        gid = f"gap_r{trigger_round}_{counter:02d}"
        counter += 1
        return gid

    # 1. Sub-questions with no associated claims or zero retrieved passages.
    round_suffix = (
        "empirical study benchmark" if trigger_round == 0 else "review limitations comparison"
    )
    claims_by_sq: dict[UUID, list[Claim]] = {}
    for claim in claims:
        if claim.sub_question_id is not None:
            claims_by_sq.setdefault(claim.sub_question_id, []).append(claim)

    for sq in sub_questions:
        sq_claims = claims_by_sq.get(sq.id, [])
        if not passage_rows or not sq_claims:
            gaps.append(
                EvidenceGapRecord(
                    id=_next_id(),
                    sub_question_id=sq.id,
                    gap_type="missing_passages",
                    priority="high",
                    description=f"Sub-question lacks extracted evidence passages: {sq.question}",
                    status="unresolved",
                    trigger_round=trigger_round,
                    suggested_queries=[
                        _build_targeted_query(sq.question, round_suffix),
                    ],
                )
            )

    # 2. Unsupported, disputed, or abstract/snippet-only claims.
    for claim in claims:
        if claim.aggregate_status == AggregateClaimStatus.UNSUPPORTED:
            gaps.append(
                EvidenceGapRecord(
                    id=_next_id(),
                    sub_question_id=claim.sub_question_id,
                    claim_ids=[claim.id],
                    gap_type="unsupported_claim",
                    priority="high",
                    description=f"Claim has no direct supporting/contradicting evidence: "
                    f"{claim.claim_text}",
                    status="unresolved",
                    trigger_round=trigger_round,
                    suggested_queries=[
                        _build_targeted_query(claim.claim_text, "evidence evaluation"),
                    ],
                )
            )
        elif claim.aggregate_status == AggregateClaimStatus.DISPUTED:
            gaps.append(
                EvidenceGapRecord(
                    id=_next_id(),
                    sub_question_id=claim.sub_question_id,
                    claim_ids=[claim.id],
                    gap_type="disputed_claim",
                    priority="medium",
                    description=f"Claim has conflicting evidence requiring broader coverage: "
                    f"{claim.claim_text}",
                    status="unresolved",
                    trigger_round=trigger_round,
                    suggested_queries=[
                        _build_targeted_query(claim.claim_text, "comparison limitations"),
                    ],
                )
            )
        elif claim.aggregate_status == AggregateClaimStatus.SUPPORTED:
            linked_pairs = [
                passage_by_id[link.passage_id]
                for link in claim.evidence_links
                if link.passage_id in passage_by_id
            ]
            if linked_pairs and all(
                p.passage_type in {PassageType.ABSTRACT, PassageType.SNIPPET}
                or s.access_status != SourceAccessStatus.FULL_TEXT_ACCESSIBLE
                for p, s in linked_pairs
            ):
                gaps.append(
                    EvidenceGapRecord(
                        id=_next_id(),
                        sub_question_id=claim.sub_question_id,
                        claim_ids=[claim.id],
                        gap_type="abstract_or_snippet_only",
                        priority="low",
                        description=(
                            f"Supported claim relies only on abstract/snippet access: "
                            f"{claim.claim_text}"
                        ),
                        status="unresolved",
                        trigger_round=trigger_round,
                        suggested_queries=[
                            _build_targeted_query(claim.claim_text, "full text pdf study"),
                        ],
                    )
                )

    gaps.sort(key=lambda g: _PRIORITY_RANK[g.priority])
    return gaps


async def run_bounded_gap_search(
    db: AsyncSession,
    *,
    session_id: UUID,
    max_rounds: int = MAX_GAP_SEARCH_ROUNDS,
    round_executor: RoundExecutor | None = None,
    should_cancel: Callable[[], bool] | None = None,
    re_detect_after_round: bool = True,
) -> GapSearchSummary:
    """Execute targeted gap searches strictly capped at `MAX_GAP_SEARCH_ROUNDS` (2).

    Stops early if:
    - No material gaps exist after round 0.
    - No non-duplicate targeted queries remain.
    - A follow-up round yields 0 new sources and 0 new passages.
    - Cancellation is requested.
    """
    hard_cap = max(0, min(max_rounds, MAX_GAP_SEARCH_ROUNDS))

    prior_runs = list(
        (await db.execute(select(SearchRun).where(SearchRun.session_id == session_id)))
        .scalars()
        .all()
    )
    seen_queries: set[str] = {_normalize_query(run.query) for run in prior_runs if run.query}

    round_zero = GapSearchRoundRecord(
        round_number=0,
        queries=[run.query for run in prior_runs if run.round_number == 0],
        note="Initial search round executed from the approved research plan.",
    )
    rounds: list[GapSearchRoundRecord] = [round_zero]

    initial_gaps = await detect_evidence_gaps(db, session_id=session_id, trigger_round=0)
    if not initial_gaps:
        return GapSearchSummary(
            ran=False,
            max_rounds=hard_cap,
            rounds_completed=0,
            stop_reason="no_gaps_detected",
            stopped_early=False,
            rounds=rounds,
            gaps=[],
        )

    if hard_cap == 0 or round_executor is None:
        return GapSearchSummary(
            ran=False,
            max_rounds=hard_cap,
            rounds_completed=0,
            stop_reason="round_limit_reached" if hard_cap == 0 else "no_new_evidence",
            stopped_early=hard_cap > 0,
            rounds=rounds,
            gaps=initial_gaps,
        )

    active_gaps = list(initial_gaps)
    rounds_completed = 0
    stop_reason: GapStopReason = "round_limit_reached"
    stopped_early = False

    for round_number in range(1, hard_cap + 1):
        if should_cancel is not None and should_cancel():
            stop_reason = "cancelled"
            stopped_early = True
            break

        candidate_queries = [q for gap in active_gaps for q in gap.suggested_queries]
        targeted_queries = suppress_duplicate_queries(candidate_queries, seen_queries)
        if not targeted_queries:
            stop_reason = "no_new_evidence"
            stopped_early = True
            break

        trigger_ids = [gap.id for gap in active_gaps]
        trigger_reason = active_gaps[0].description

        await publish_event(
            db,
            session_id=session_id,
            event_type=EventType.GAP_SEARCH_STARTED,
            payload={
                "round_number": round_number,
                "gap_count": len(active_gaps),
                "query_count": len(targeted_queries),
            },
        )
        await db.commit()

        new_sources, new_passages = await round_executor(round_number, targeted_queries)
        rounds_completed = round_number
        no_progress = new_sources <= 0 and new_passages <= 0

        round_record = GapSearchRoundRecord(
            round_number=round_number,
            triggered_by_gap_ids=trigger_ids,
            trigger_reason=trigger_reason,
            queries=targeted_queries,
            new_sources_found=max(0, new_sources),
            new_passages_found=max(0, new_passages),
            stopped_early=no_progress,
            stop_reason="no_new_evidence" if no_progress else None,
        )
        rounds.append(round_record)

        await publish_event(
            db,
            session_id=session_id,
            event_type=EventType.GAP_SEARCH_COMPLETED,
            payload={
                "round_number": round_number,
                "new_sources_found": max(0, new_sources),
                "new_passages_found": max(0, new_passages),
                "stopped_early": no_progress,
            },
        )
        await db.commit()

        if no_progress:
            for gap in active_gaps:
                gap.resolution_note = (
                    f"Follow-up round {round_number} returned no useful new evidence; "
                    f"stopped early."
                )
            stop_reason = "no_new_evidence"
            stopped_early = True
            break

        if re_detect_after_round:
            remaining = await detect_evidence_gaps(
                db, session_id=session_id, trigger_round=round_number
            )
            if not remaining:
                for gap in active_gaps:
                    gap.status = "resolved"
                    gap.resolution_note = f"Resolved after follow-up round {round_number}."
                stop_reason = "all_gaps_resolved"
                break
            active_gaps = remaining
        else:
            for gap in active_gaps:
                gap.status = "partially_resolved"
                gap.resolution_note = (
                    f"Round {round_number} added {new_sources} source(s) and "
                    f"{new_passages} passage(s)."
                )

    return GapSearchSummary(
        ran=rounds_completed > 0,
        max_rounds=hard_cap,
        rounds_completed=rounds_completed,
        stop_reason=stop_reason,
        stopped_early=stopped_early,
        rounds=rounds,
        gaps=active_gaps,
    )
