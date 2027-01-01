"""Session-scoped grounded follow-up Q&A service using stored verified evidence."""

import re
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.enums import AggregateClaimStatus, EvidenceRelation, MessageRole
from app.db.models.evidence import Claim, Source, SourcePassage
from app.db.models.output import FollowUpMessage
from app.schemas.follow_up import AskFollowUpResponse, FollowUpCitationSchema
from app.services.sessions import get_session

_WORD_RE = re.compile(r"[a-z0-9]{3,}")
_STOPWORDS = frozenset(
    {
        "the",
        "and",
        "for",
        "with",
        "that",
        "this",
        "from",
        "are",
        "was",
        "were",
        "how",
        "what",
        "when",
        "does",
        "about",
        "into",
        "have",
        "has",
        "had",
        "can",
        "will",
        "would",
        "should",
    }
)


def _content_tokens(text: str) -> set[str]:
    return {tok for tok in _WORD_RE.findall(text.lower()) if tok not in _STOPWORDS}


def _score_claim_overlap(question_tokens: set[str], claim: Claim) -> float:
    if not question_tokens:
        return 0.0
    claim_tokens = _content_tokens(claim.claim_text)
    if not claim_tokens:
        return 0.0
    overlap = len(question_tokens & claim_tokens)
    return overlap / len(question_tokens)


async def answer_follow_up_question(
    db: AsyncSession,
    *,
    session_id: UUID,
    question: str,
) -> AskFollowUpResponse:
    """Answer a follow-up question strictly from one session's stored claims/evidence.

    - Never queries outside sessions or presents external knowledge as session facts.
    - Explicitly returns `insufficient_evidence=True` when no stored claims match.
    - Always preserves contradictory/disputed claims when relevant.
    - Persists both user and assistant messages in `follow_up_messages`.
    """
    await get_session(db, session_id)
    cleaned_question = " ".join(question.split()).strip()

    user_msg = FollowUpMessage(
        session_id=session_id,
        role=MessageRole.USER,
        content=cleaned_question,
        citation_refs=[],
    )
    db.add(user_msg)
    await db.flush()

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

    q_tokens = _content_tokens(cleaned_question)
    scored: list[tuple[float, Claim]] = []
    for claim in claims:
        score = _score_claim_overlap(q_tokens, claim)
        if score >= 0.25:
            scored.append((score, claim))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    matched_claims = [claim for _score, claim in scored[:5]]

    # Look up source titles strictly within this session.
    passage_ids = [
        link.passage_id for claim in matched_claims for link in claim.evidence_links
    ]
    passage_to_title: dict[UUID, str] = {}
    if passage_ids:
        rows = (
            await db.execute(
                select(SourcePassage.id, Source.title)
                .join(Source, SourcePassage.source_id == Source.id)
                .where(
                    SourcePassage.id.in_(passage_ids),
                    SourcePassage.session_id == session_id,
                )
            )
        ).all()
        passage_to_title = {pid: title for pid, title in rows}

    if not matched_claims:
        answer_blocks = [
            "Insufficient evidence in this research set to answer this question reliably. "
            "No live web search was performed; consider starting a new research session with "
            "broader scope."
        ]
        insufficient = True
        has_contradiction = False
        citations: list[FollowUpCitationSchema] = []
    else:
        insufficient = all(
            c.aggregate_status
            in {AggregateClaimStatus.UNSUPPORTED, AggregateClaimStatus.NEEDS_REVIEW}
            for c in matched_claims
        )
        has_contradiction = any(
            c.aggregate_status in {AggregateClaimStatus.DISPUTED, AggregateClaimStatus.CONTRADICTED}
            or any(link.relation == EvidenceRelation.CONTRADICTS for link in c.evidence_links)
            for c in matched_claims
        )

        citations = []
        answer_blocks = []
        for idx, claim in enumerate(matched_claims, start=1):
            primary_link = claim.evidence_links[0] if claim.evidence_links else None
            relation = primary_link.relation if primary_link else None
            source_title = (
                passage_to_title.get(primary_link.passage_id) if primary_link else None
            )
            citations.append(
                FollowUpCitationSchema(
                    claim_id=claim.id,
                    label=f"[claim-{idx}]",
                    claim_status=claim.aggregate_status,
                    relation=relation,
                    source_title=source_title,
                )
            )
            answer_blocks.append(
                f"[{claim.aggregate_status.value}] {claim.claim_text}"
            )

        if has_contradiction:
            answer_blocks.append(
                "Note: Conflicting or contradicting evidence exists within this session's "
                "stored claims and has been preserved above."
            )
        if insufficient:
            answer_blocks.append(
                "Note: Matched claims are currently unsupported or awaiting review — insufficient "
                "evidence in this research set to treat this answer as confirmed."
            )

    assistant_msg = FollowUpMessage(
        session_id=session_id,
        role=MessageRole.ASSISTANT,
        content="\n\n".join(answer_blocks),
        citation_refs=[c.model_dump(mode="json") for c in citations],
    )
    db.add(assistant_msg)
    await db.commit()

    return AskFollowUpResponse(
        id=assistant_msg.id,
        session_id=session_id,
        question=cleaned_question,
        answer_blocks=answer_blocks,
        citations=citations,
        insufficient_evidence=insufficient,
        has_contradictory_evidence=has_contradiction,
        used_new_search=False,
        created_at=assistant_msg.created_at,
    )
