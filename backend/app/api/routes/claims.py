"""REST routes for listing extracted claims for a research session."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import AggregateClaimStatus
from app.db.session import get_db_session
from app.schemas.claim import ClaimResponse
from app.schemas.common import ErrorResponse
from app.services.claim_extraction import list_session_claims

router = APIRouter(tags=["claims"])


@router.get(
    "/sessions/{session_id}/claims",
    response_model=list[ClaimResponse],
    responses={
        status.HTTP_404_NOT_FOUND: {"model": ErrorResponse},
        status.HTTP_422_UNPROCESSABLE_CONTENT: {"model": ErrorResponse},
    },
)
async def read_session_claims(
    session_id: UUID,
    aggregate_status: AggregateClaimStatus | None = Query(default=None),
    db: AsyncSession = Depends(get_db_session),
) -> list[ClaimResponse]:
    """List extracted atomic claims and their linked passage IDs for one session."""
    claims = await list_session_claims(
        db,
        session_id=session_id,
        aggregate_status=aggregate_status,
    )
    return [
        ClaimResponse(
            id=claim.id,
            session_id=claim.session_id,
            sub_question_id=claim.sub_question_id,
            claim_text=claim.claim_text,
            claim_type=claim.claim_type,
            aggregate_status=claim.aggregate_status,
            qualifications=list(claim.qualifications or []),
            verification_rationale=claim.verification_rationale,
            extraction_model=claim.extraction_model,
            extraction_prompt_version=claim.extraction_prompt_version,
            passage_ids=list(dict.fromkeys(link.passage_id for link in claim.evidence_links)),
            created_at=claim.created_at,
            updated_at=claim.updated_at,
        )
        for claim in claims
    ]
