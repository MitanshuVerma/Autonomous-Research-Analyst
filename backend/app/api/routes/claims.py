"""REST routes for listing extracted claims and inspecting claim verification details."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import AggregateClaimStatus, SourceAccessStatus
from app.db.models.evidence import Source, SourcePassage
from app.db.models.session import ResearchPlan, SubQuestion
from app.db.session import get_db_session
from app.schemas.claim import ClaimResponse, ClaimsListResponse
from app.schemas.common import ErrorResponse
from app.schemas.evidence import ClaimDetailResponse
from app.services.claim_extraction import list_session_claims
from app.services.verification import get_claim_detail

router = APIRouter(tags=["claims"])


@router.get(
    "/sessions/{session_id}/claims",
    response_model=ClaimsListResponse,
    responses={
        status.HTTP_404_NOT_FOUND: {"model": ErrorResponse},
        status.HTTP_422_UNPROCESSABLE_CONTENT: {"model": ErrorResponse},
    },
)
async def read_session_claims(
    session_id: UUID,
    aggregate_status: AggregateClaimStatus | None = Query(default=None),
    db: AsyncSession = Depends(get_db_session),
) -> ClaimsListResponse:
    """List extracted atomic claims, verification metadata, and linked passage IDs."""
    claims = await list_session_claims(
        db,
        session_id=session_id,
        aggregate_status=aggregate_status,
    )

    # Fetch sub-question labels and passage->source access statuses within this session.
    sq_rows = (
        await db.execute(
            select(SubQuestion.id, SubQuestion.question)
            .join(ResearchPlan, SubQuestion.plan_id == ResearchPlan.id)
            .where(ResearchPlan.session_id == session_id)
        )
    ).all()
    sq_text_map = {sq_id: q_text for sq_id, q_text in sq_rows}

    psg_rows = (
        await db.execute(
            select(SourcePassage.id, Source.id, Source.access_status)
            .join(Source, SourcePassage.source_id == Source.id)
            .where(SourcePassage.session_id == session_id)
        )
    ).all()
    passage_source_map: dict[UUID, tuple[UUID, SourceAccessStatus]] = {
        pid: (sid, access) for pid, sid, access in psg_rows
    }

    items: list[ClaimResponse] = []
    for claim in claims:
        passage_ids = list(dict.fromkeys(link.passage_id for link in claim.evidence_links))
        source_ids: set[UUID] = set()
        access_statuses: list[SourceAccessStatus] = []
        for pid in passage_ids:
            info = passage_source_map.get(pid)
            if info is None:
                continue
            sid, access = info
            source_ids.add(sid)
            if access not in access_statuses:
                access_statuses.append(access)

        is_verified = any(
            bool(link.prompt_version and link.prompt_version.startswith("verification."))
            for link in claim.evidence_links
        )
        items.append(
            ClaimResponse(
                id=claim.id,
                session_id=claim.session_id,
                sub_question_id=claim.sub_question_id,
                sub_question_text=(
                    sq_text_map.get(claim.sub_question_id) if claim.sub_question_id else None
                ),
                claim_text=claim.claim_text,
                claim_type=claim.claim_type,
                aggregate_status=claim.aggregate_status,
                verified=is_verified,
                qualifications=list(claim.qualifications or []),
                verification_rationale=claim.verification_rationale,
                linked_source_count=len(source_ids),
                linked_passage_count=len(passage_ids),
                source_access_statuses=access_statuses,
                extraction_model=claim.extraction_model,
                extraction_prompt_version=claim.extraction_prompt_version,
                passage_ids=passage_ids,
                created_at=claim.created_at,
                updated_at=claim.updated_at,
            )
        )

    return ClaimsListResponse(claims=items, total_count=len(items))


@router.get(
    "/claims/{claim_id}",
    response_model=ClaimDetailResponse,
    responses={
        status.HTTP_404_NOT_FOUND: {"model": ErrorResponse},
        status.HTTP_422_UNPROCESSABLE_CONTENT: {"model": ErrorResponse},
    },
)
async def read_claim_detail(
    claim_id: UUID,
    include_history: bool = Query(default=False),
    db: AsyncSession = Depends(get_db_session),
) -> ClaimDetailResponse:
    """Return claim verification status, rationale, and linked evidence passages."""
    return await get_claim_detail(db, claim_id=claim_id, include_history=include_history)
