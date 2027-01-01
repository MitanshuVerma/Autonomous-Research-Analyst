"""Claim-level passage verification service and deterministic status aggregator.

Design guarantees:
- Verifier sees ONLY the claim and one supplied passage + source metadata.
- Exact quotes are validated verbatim against stored passage text; mismatches are omitted.
- Aggregate statuses follow a strict deterministic policy:
    * `disputed`: both material support and material contradiction exist.
    * `supported`: direct support with no material contradiction.
    * `contradicted`: direct contradiction with no material support.
    * `needs_review`: verifier failure, unverified/pending state, or unclear-only evidence.
    * `unsupported`: verified passages show neither direct support nor contradiction.
- Prior verification rows in `claim_evidence` are preserved (append-only history).
"""

import json
import logging
from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import (
    AggregateClaimStatus,
    EventType,
    EvidenceRelation,
    PassageType,
    SourceAccessStatus,
)
from app.core.errors import NotFoundError, ValidationAppError
from app.db.models.evidence import Claim, ClaimEvidence, Source, SourcePassage
from app.prompts.verification import (
    VERIFICATION_PROMPT_VERSION,
    VERIFICATION_SYSTEM_PROMPT,
    build_verification_user_prompt,
)
from app.providers.llm import LLMProvider
from app.schemas.evidence import (
    ClaimDetailResponse,
    ClaimEvidenceItemResponse,
    EvidencePassageSummary,
    EvidenceSourceSummary,
    VerificationVerdictDraft,
)
from app.services.event_publisher import publish_event

logger = logging.getLogger("app.services.verification")

_EVIDENCE_SCOPE_CAVEAT = (
    "Status reflects collected source passages only; does not guarantee universal truth."
)


@dataclass(frozen=True, slots=True)
class ClaimVerificationResult:
    """Result returned after verifying one claim across its linked passages."""

    claim_id: UUID
    aggregate_status: AggregateClaimStatus
    verified_count: int
    failed_count: int
    rationale: str


def _extract_json_object(raw_text: str) -> str:
    stripped = raw_text.strip()
    if stripped.startswith("```"):
        lines = stripped.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        return "\n".join(lines).strip()
    return stripped


def validate_exact_quote(quote: str | None, passage_text: str) -> tuple[str | None, bool]:
    """Return `(quote, True)` strictly if `quote` matches verbatim inside `passage_text`.

    If `quote` is empty or does not appear verbatim in the stored passage text,
    it is omitted (`(None, False)`) so unverified paraphrases are never quoted.
    """
    if not quote:
        return None, False
    cleaned = quote.strip()
    if not cleaned:
        return None, False
    if cleaned in passage_text:
        return cleaned, True
    return None, False


def compute_aggregate_status(
    relations: Sequence[EvidenceRelation],
    *,
    verification_failed: bool = False,
) -> tuple[AggregateClaimStatus, str]:
    """Deterministically compute aggregate claim status and concise rationale."""
    if verification_failed:
        return (
            AggregateClaimStatus.NEEDS_REVIEW,
            f"Verification failed or was incomplete for one or more passages. "
            f"{_EVIDENCE_SCOPE_CAVEAT}",
        )

    if not relations:
        return (
            AggregateClaimStatus.NEEDS_REVIEW,
            f"Verification has not run against any stored passages yet. {_EVIDENCE_SCOPE_CAVEAT}",
        )

    supports = sum(1 for r in relations if r == EvidenceRelation.SUPPORTS)
    contradicts = sum(1 for r in relations if r == EvidenceRelation.CONTRADICTS)
    unclear = sum(1 for r in relations if r == EvidenceRelation.UNCLEAR)
    mentions = sum(1 for r in relations if r == EvidenceRelation.MENTIONS_ONLY)
    unrelated = sum(1 for r in relations if r == EvidenceRelation.UNRELATED)

    if supports > 0 and contradicts > 0:
        return (
            AggregateClaimStatus.DISPUTED,
            f"Conflicting evidence preserved: {supports} supporting and {contradicts} "
            f"contradicting passage(s). {_EVIDENCE_SCOPE_CAVEAT}",
        )
    if supports > 0:
        return (
            AggregateClaimStatus.SUPPORTED,
            f"Directly supported by {supports} collected passage(s) with no material "
            f"contradiction found. {_EVIDENCE_SCOPE_CAVEAT}",
        )
    if contradicts > 0:
        return (
            AggregateClaimStatus.CONTRADICTED,
            f"Directly contradicted by {contradicts} collected passage(s) with no offsetting "
            f"support found. {_EVIDENCE_SCOPE_CAVEAT}",
        )
    if unclear > 0:
        return (
            AggregateClaimStatus.NEEDS_REVIEW,
            f"Evidence is unclear or insufficient to classify support ({unclear} unclear "
            f"passage(s)). {_EVIDENCE_SCOPE_CAVEAT}",
        )
    return (
        AggregateClaimStatus.UNSUPPORTED,
        f"No direct support or contradiction found across {mentions + unrelated} assessed "
        f"passage(s) ({mentions} mentions_only, {unrelated} unrelated). {_EVIDENCE_SCOPE_CAVEAT}",
    )


def _latest_evidence_by_passage(links: Sequence[ClaimEvidence]) -> list[ClaimEvidence]:
    """Keep the latest verification record per `passage_id` while DB retains full history.

    Verified records (`verification.*`) always supersede unverified extraction stubs,
    even when both rows share the same clock timestamp.
    """
    latest: dict[UUID, ClaimEvidence] = {}
    ordered = sorted(
        links,
        key=lambda link: (_is_verified_link(link), link.created_at, str(link.id)),
    )
    for link in ordered:
        latest[link.passage_id] = link
    return list(latest.values())


def _is_verified_link(link: ClaimEvidence) -> bool:
    return bool(link.prompt_version and link.prompt_version.startswith("verification."))


def _extract_providers(source: Source) -> list[str]:
    meta = source.provider_metadata or {}
    providers = meta.get("providers")
    if isinstance(providers, list):
        return [str(p) for p in providers if p]
    if isinstance(meta.get("provider"), str) and meta["provider"]:
        return [meta["provider"]]
    return []


async def verify_claim(
    db: AsyncSession,
    *,
    claim_id: UUID,
    session_id: UUID | None = None,
    llm_provider: LLMProvider,
) -> ClaimVerificationResult:
    """Verify one claim against every distinct linked passage belonging to the same session.

    Preserves prior `claim_evidence` rows by inserting new verification records
    instead of overwriting history. Never lets a verifier failure silently mark
    a claim as `supported` or `unsupported` — sets `needs_review`.
    """
    claim = await db.get(Claim, claim_id)
    if claim is None:
        raise NotFoundError(f"Claim '{claim_id}' was not found.")
    if session_id is not None and claim.session_id != session_id:
        raise ValidationAppError(
            message="Claim does not belong to the requested session.",
            code="cross_session_reference",
        )

    existing_links = list(
        (
            await db.execute(
                select(ClaimEvidence)
                .where(ClaimEvidence.claim_id == claim.id)
                .order_by(ClaimEvidence.created_at.asc())
            )
        )
        .scalars()
        .all()
    )
    passage_ids = list(dict.fromkeys(link.passage_id for link in existing_links))

    if not passage_ids:
        status, rationale = compute_aggregate_status([], verification_failed=False)
        claim.aggregate_status = status
        claim.verification_rationale = rationale
        await db.commit()
        return ClaimVerificationResult(
            claim_id=claim.id,
            aggregate_status=status,
            verified_count=0,
            failed_count=0,
            rationale=rationale,
        )

    rows = (
        await db.execute(
            select(SourcePassage, Source)
            .join(Source, SourcePassage.source_id == Source.id)
            .where(SourcePassage.id.in_(passage_ids))
        )
    ).all()

    passage_map: dict[UUID, tuple[SourcePassage, Source]] = {}
    for passage, source in rows:
        if passage.session_id != claim.session_id or source.session_id != claim.session_id:
            raise ValidationAppError(
                message="Evidence passage belongs to a different research session.",
                code="cross_session_reference",
            )
        passage_map[passage.id] = (passage, source)

    schema = VerificationVerdictDraft.model_json_schema()
    verified_count = 0
    failed_count = 0
    relations_for_aggregation: list[EvidenceRelation] = []

    for pid in passage_ids:
        pair = passage_map.get(pid)
        if pair is None:
            failed_count += 1
            continue
        passage, source = pair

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
            validated_quote, _matched = validate_exact_quote(verdict.exact_quote, passage.text)
            rationale = verdict.rationale
            if (
                passage.passage_type == PassageType.ABSTRACT
                or source.access_status == SourceAccessStatus.ABSTRACT_ONLY
            ) and "abstract" not in rationale.lower():
                rationale = f"{rationale} (Abstract only — full paper was not checked.)"

            db.add(
                ClaimEvidence(
                    session_id=claim.session_id,
                    claim_id=claim.id,
                    passage_id=passage.id,
                    relation=verdict.relation,
                    rationale=rationale,
                    evidence_span=validated_quote,
                    model_name=response.model_name,
                    prompt_version=VERIFICATION_PROMPT_VERSION,
                )
            )
            relations_for_aggregation.append(verdict.relation)
            verified_count += 1
        except (json.JSONDecodeError, ValidationError, Exception) as exc:
            logger.warning(
                "verification.passage_failed",
                extra={
                    "claim_id": str(claim.id),
                    "passage_id": str(passage.id),
                    "error_type": type(exc).__name__,
                },
            )
            db.add(
                ClaimEvidence(
                    session_id=claim.session_id,
                    claim_id=claim.id,
                    passage_id=passage.id,
                    relation=EvidenceRelation.UNCLEAR,
                    rationale="Verifier call failed or returned invalid output; marked for review.",
                    evidence_span=None,
                    model_name=llm_provider.model_name,
                    prompt_version=VERIFICATION_PROMPT_VERSION,
                )
            )
            failed_count += 1

    await db.flush()

    agg_status, agg_rationale = compute_aggregate_status(
        relations_for_aggregation,
        verification_failed=failed_count > 0,
    )
    claim.aggregate_status = agg_status
    claim.verification_rationale = agg_rationale
    await db.flush()

    await publish_event(
        db,
        session_id=claim.session_id,
        event_type=EventType.CLAIM_VERIFIED,
        payload={
            "claim_id": str(claim.id),
            "aggregate_status": agg_status.value,
            "verified_passages": verified_count,
            "failed_passages": failed_count,
        },
    )
    await db.commit()

    return ClaimVerificationResult(
        claim_id=claim.id,
        aggregate_status=agg_status,
        verified_count=verified_count,
        failed_count=failed_count,
        rationale=agg_rationale,
    )


async def get_claim_detail(
    db: AsyncSession,
    *,
    claim_id: UUID,
    include_history: bool = False,
) -> ClaimDetailResponse:
    """Return claim metadata, aggregate status, and verified evidence items."""
    claim = await db.get(Claim, claim_id)
    if claim is None:
        raise NotFoundError(f"Claim '{claim_id}' was not found.")

    links = list(
        (
            await db.execute(
                select(ClaimEvidence)
                .where(ClaimEvidence.claim_id == claim.id)
                .order_by(ClaimEvidence.created_at.asc())
            )
        )
        .scalars()
        .all()
    )
    selected_links = links if include_history else _latest_evidence_by_passage(links)
    passage_ids = list(dict.fromkeys(link.passage_id for link in selected_links))

    passage_map: dict[UUID, tuple[SourcePassage, Source]] = {}
    if passage_ids:
        rows = (
            await db.execute(
                select(SourcePassage, Source)
                .join(Source, SourcePassage.source_id == Source.id)
                .where(
                    SourcePassage.id.in_(passage_ids),
                    SourcePassage.session_id == claim.session_id,
                )
            )
        ).all()
        passage_map = {passage.id: (passage, source) for passage, source in rows}

    evidence_items: list[ClaimEvidenceItemResponse] = []
    for link in selected_links:
        pair = passage_map.get(link.passage_id)
        if pair is None:
            continue
        passage, source = pair
        validated_span, span_valid = validate_exact_quote(link.evidence_span, passage.text)
        # Only report span_validated=True when it was actually checked & matched verbatim.
        if not _is_verified_link(link):
            span_valid = False
            validated_span = None

        evidence_items.append(
            ClaimEvidenceItemResponse(
                id=link.id,
                claim_id=claim.id,
                passage_id=passage.id,
                source_id=source.id,
                relation=link.relation,
                rationale=link.rationale,
                evidence_span=validated_span,
                span_validated=span_valid,
                model_name=link.model_name,
                prompt_version=link.prompt_version,
                created_at=link.created_at,
                passage=EvidencePassageSummary(
                    id=passage.id,
                    source_id=source.id,
                    text=passage.text,
                    passage_type=passage.passage_type,
                    page_number=passage.page_number,
                    section_title=passage.section_title,
                    paragraph_index=passage.paragraph_index,
                    start_offset=passage.start_offset,
                    end_offset=passage.end_offset,
                ),
                source=EvidenceSourceSummary(
                    id=source.id,
                    title=source.title,
                    authors=list(source.authors or []),
                    publication_date=source.publication_date,
                    venue=source.venue,
                    canonical_url=source.canonical_url,
                    source_type=source.source_type,
                    access_status=source.access_status,
                    providers=_extract_providers(source),
                ),
            )
        )

    return ClaimDetailResponse(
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
        created_at=claim.created_at,
        updated_at=claim.updated_at,
        evidence=evidence_items,
    )
