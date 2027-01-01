"""Atomic claim extraction service with ID validation, repair loop, and deduplication."""

import json
import logging
import re
from collections.abc import Sequence
from dataclasses import dataclass
from difflib import SequenceMatcher
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.enums import (
    AggregateClaimStatus,
    ClaimType,
    EventType,
    EvidenceRelation,
    PassageType,
    SourceAccessStatus,
    SourceType,
)
from app.core.errors import ValidationAppError
from app.db.models.evidence import Claim, ClaimEvidence, Source, SourcePassage
from app.prompts.claim_extraction import (
    CLAIM_EXTRACTION_PROMPT_VERSION,
    CLAIM_EXTRACTION_SYSTEM_PROMPT,
    PassagePromptItem,
    build_claim_extraction_repair_prompt,
    build_claim_extraction_user_prompt,
)
from app.providers.llm import LLMProvider
from app.schemas.claim import ExtractedClaimDraft, ExtractedClaimsBatch
from app.services.event_publisher import publish_event
from app.services.sessions import get_session

logger = logging.getLogger("app.services.claim_extraction")

_NON_ALNUM_RE = re.compile(r"[^a-z0-9\s]+")
_HEDGING_TERMS = frozenset(
    {
        "may",
        "might",
        "could",
        "appears",
        "appear",
        "suggests",
        "suggest",
        "possibly",
        "potentially",
        "likely",
        "unlikely",
        "associated",
        "correlated",
    }
)


@dataclass(frozen=True, slots=True)
class ClaimExtractionSummary:
    """Summary returned after extracting and persisting claims for a batch of passages."""

    created_claims: int
    merged_claims: int
    claims: list[Claim]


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


def _normalize_text(text: str) -> str:
    return " ".join(_NON_ALNUM_RE.sub(" ", text.lower()).split())


def _extract_hedging_signature(text: str) -> frozenset[str]:
    tokens = set(_normalize_text(text).split())
    return frozenset(tokens & _HEDGING_TERMS)


def _normalize_qualification_set(qualifications: Sequence[str]) -> frozenset[str]:
    return frozenset(_normalize_text(q) for q in qualifications if _normalize_text(q))


def claims_are_conservatively_duplicate(
    text_a: str,
    type_a: ClaimType,
    quals_a: Sequence[str],
    text_b: str,
    type_b: ClaimType,
    quals_b: Sequence[str],
) -> bool:
    """Return True only when claim text, type, hedging strength, and qualifications match."""
    if type_a != type_b:
        return False

    # Never collapse hedged ("may/might/could") claims into stronger assertions.
    if _extract_hedging_signature(text_a) != _extract_hedging_signature(text_b):
        return False

    # Preserve distinct populations, timeframes, conditions, or source caveats.
    if _normalize_qualification_set(quals_a) != _normalize_qualification_set(quals_b):
        return False

    norm_a = _normalize_text(text_a)
    norm_b = _normalize_text(text_b)
    if not norm_a or not norm_b:
        return False
    if norm_a == norm_b:
        return True
    return SequenceMatcher(None, norm_a, norm_b).ratio() >= 0.92


def _validate_batch_and_ids(
    raw_text: str,
    *,
    allowed_passage_ids: set[UUID],
) -> ExtractedClaimsBatch:
    cleaned = _extract_json_object(raw_text)
    parsed = json.loads(cleaned)
    batch = ExtractedClaimsBatch.model_validate(parsed)

    unknown_ids: set[UUID] = set()
    for claim in batch.claims:
        for pid in claim.passage_ids:
            if pid not in allowed_passage_ids:
                unknown_ids.add(pid)

    if unknown_ids:
        formatted = ", ".join(sorted(str(pid) for pid in unknown_ids))
        raise ValueError(f"Claim referenced unknown passage_ids not in supplied set: {formatted}")

    return batch


def _augment_source_qualifications(
    qualifications: list[str],
    referenced_passages: list[tuple[SourcePassage, Source]],
) -> list[str]:
    """Ensure preprint and abstract-only provenance distinctions are never lost."""
    result = list(qualifications)
    existing_norm = {_normalize_text(q) for q in result}

    def _add_if_missing(note: str) -> None:
        key = _normalize_text(note)
        if key not in existing_norm:
            existing_norm.add(key)
            result.append(note)

    if referenced_passages:
        if all(
            passage.passage_type == PassageType.ABSTRACT
            or source.access_status == SourceAccessStatus.ABSTRACT_ONLY
            for passage, source in referenced_passages
        ):
            _add_if_missing("Source basis: abstract-only (full paper not inspected)")

        if any(source.source_type == SourceType.PREPRINT for _, source in referenced_passages):
            _add_if_missing("Source type: includes preprint (may not be peer-reviewed)")

    return result


async def extract_claims_batch(
    *,
    sub_question_text: str,
    passages: Sequence[PassagePromptItem],
    llm_provider: LLMProvider,
) -> tuple[ExtractedClaimsBatch, str]:
    """Run LLM extraction with strict passage-ID validation and one bounded repair attempt."""
    if not passages:
        return ExtractedClaimsBatch(claims=[]), llm_provider.model_name

    allowed_ids = [p.passage_id for p in passages]
    allowed_set = set(allowed_ids)
    schema = ExtractedClaimsBatch.model_json_schema()

    first_response = await llm_provider.generate_json(
        system_prompt=CLAIM_EXTRACTION_SYSTEM_PROMPT,
        user_prompt=build_claim_extraction_user_prompt(
            sub_question_text=sub_question_text,
            passages=passages,
        ),
        json_schema=schema,
        temperature=0.1,
    )

    try:
        batch = _validate_batch_and_ids(first_response.text, allowed_passage_ids=allowed_set)
        return batch, first_response.model_name
    except (json.JSONDecodeError, ValidationError, ValueError) as first_error:
        logger.warning(
            "claim_extraction.validation_failed_retrying_once",
            extra={"error_type": type(first_error).__name__},
        )
        repair_response = await llm_provider.generate_json(
            system_prompt=CLAIM_EXTRACTION_SYSTEM_PROMPT,
            user_prompt=build_claim_extraction_repair_prompt(
                sub_question_text=sub_question_text,
                allowed_passage_ids=allowed_ids,
                previous_output=first_response.text,
                validation_error=str(first_error),
            ),
            json_schema=schema,
            temperature=0.0,
        )
        try:
            batch = _validate_batch_and_ids(repair_response.text, allowed_passage_ids=allowed_set)
            return batch, repair_response.model_name
        except (json.JSONDecodeError, ValidationError, ValueError) as second_error:
            logger.error(
                "claim_extraction.validation_failed_after_repair",
                extra={"error_type": type(second_error).__name__},
            )
            raise ValidationAppError(
                message="Claim extraction failed validation or cited unknown passage IDs.",
                code="invalid_extracted_claims",
            ) from second_error


def _deduplicate_drafts(drafts: list[ExtractedClaimDraft]) -> list[ExtractedClaimDraft]:
    deduped: list[ExtractedClaimDraft] = []
    for draft in drafts:
        matched_idx: int | None = None
        for idx, existing in enumerate(deduped):
            if claims_are_conservatively_duplicate(
                existing.claim_text,
                existing.claim_type,
                existing.qualifications,
                draft.claim_text,
                draft.claim_type,
                draft.qualifications,
            ):
                matched_idx = idx
                break
        if matched_idx is not None:
            existing = deduped[matched_idx]
            merged_ids = list(dict.fromkeys([*existing.passage_ids, *draft.passage_ids]))
            deduped[matched_idx] = existing.model_copy(update={"passage_ids": merged_ids})
        else:
            deduped.append(draft)
    return deduped


async def extract_and_persist_claims(
    db: AsyncSession,
    *,
    session_id: UUID,
    sub_question_id: UUID | None,
    sub_question_text: str,
    passage_ids: Sequence[UUID],
    llm_provider: LLMProvider,
) -> ClaimExtractionSummary:
    """Extract atomic claims from session-verified passages and persist claims + links."""
    await get_session(db, session_id)
    if not passage_ids:
        return ClaimExtractionSummary(created_claims=0, merged_claims=0, claims=[])

    unique_ids = list(dict.fromkeys(passage_ids))
    rows = (
        await db.execute(
            select(SourcePassage, Source)
            .join(Source, SourcePassage.source_id == Source.id)
            .where(SourcePassage.session_id == session_id, SourcePassage.id.in_(unique_ids))
        )
    ).all()

    passage_map: dict[UUID, tuple[SourcePassage, Source]] = {
        passage.id: (passage, source) for passage, source in rows
    }
    missing = [str(pid) for pid in unique_ids if pid not in passage_map]
    if missing:
        raise ValidationAppError(
            message=f"One or more passages do not belong to session '{session_id}'.",
            code="invalid_passage_reference",
        )

    prompt_items = [
        PassagePromptItem(
            passage_id=passage.id,
            source_type=source.source_type.value,
            access_status=source.access_status.value,
            passage_type=passage.passage_type.value,
            text=passage.text,
        )
        for passage, source in rows
    ]

    batch, model_name = await extract_claims_batch(
        sub_question_text=sub_question_text,
        passages=prompt_items,
        llm_provider=llm_provider,
    )

    # Augment source caveats BEFORE deduplication so scope differences stay separated.
    augmented_drafts: list[ExtractedClaimDraft] = []
    for draft in batch.claims:
        refs = [passage_map[pid] for pid in draft.passage_ids]
        quals = _augment_source_qualifications(draft.qualifications, refs)
        augmented_drafts.append(draft.model_copy(update={"qualifications": quals}))

    deduped_drafts = _deduplicate_drafts(augmented_drafts)

    existing_stmt = (
        select(Claim)
        .options(selectinload(Claim.evidence_links))
        .where(Claim.session_id == session_id)
    )
    existing_claims = list((await db.execute(existing_stmt)).scalars().all())

    created_count = 0
    merged_count = 0
    result_claims: list[Claim] = []

    for draft in deduped_drafts:
        matched_claim = next(
            (
                claim
                for claim in existing_claims
                if claims_are_conservatively_duplicate(
                    claim.claim_text,
                    claim.claim_type,
                    list(claim.qualifications or []),
                    draft.claim_text,
                    draft.claim_type,
                    draft.qualifications,
                )
            ),
            None,
        )

        if matched_claim is not None:
            existing_pids = {link.passage_id for link in matched_claim.evidence_links}
            for pid in draft.passage_ids:
                if pid in existing_pids:
                    continue
                link = ClaimEvidence(
                    session_id=session_id,
                    claim_id=matched_claim.id,
                    passage_id=pid,
                    relation=EvidenceRelation.UNCLEAR,
                    rationale=(
                        f"Pending verification. Extraction note: {draft.extraction_rationale}"
                    ),
                    model_name=model_name,
                    prompt_version=CLAIM_EXTRACTION_PROMPT_VERSION,
                )
                db.add(link)
                matched_claim.evidence_links.append(link)
            merged_count += 1
            result_claims.append(matched_claim)
            continue

        claim = Claim(
            session_id=session_id,
            sub_question_id=sub_question_id,
            claim_text=draft.claim_text,
            claim_type=draft.claim_type,
            aggregate_status=AggregateClaimStatus.NEEDS_REVIEW,
            qualifications=list(draft.qualifications),
            extraction_model=model_name,
            extraction_prompt_version=CLAIM_EXTRACTION_PROMPT_VERSION,
        )
        db.add(claim)
        await db.flush()

        for pid in draft.passage_ids:
            db.add(
                ClaimEvidence(
                    session_id=session_id,
                    claim_id=claim.id,
                    passage_id=pid,
                    relation=EvidenceRelation.UNCLEAR,
                    rationale=(
                        f"Pending verification. Extraction note: {draft.extraction_rationale}"
                    ),
                    model_name=model_name,
                    prompt_version=CLAIM_EXTRACTION_PROMPT_VERSION,
                )
            )
        await db.flush()

        await publish_event(
            db,
            session_id=session_id,
            event_type=EventType.CLAIM_EXTRACTED,
            payload={
                "claim_id": str(claim.id),
                "claim_type": claim.claim_type.value,
                "passage_count": len(draft.passage_ids),
                "aggregate_status": claim.aggregate_status.value,
            },
        )
        existing_claims.append(claim)
        result_claims.append(claim)
        created_count += 1

    await db.commit()
    return ClaimExtractionSummary(
        created_claims=created_count,
        merged_claims=merged_count,
        claims=result_claims,
    )


async def list_session_claims(
    db: AsyncSession,
    *,
    session_id: UUID,
    aggregate_status: str | None = None,
) -> list[Claim]:
    """List extracted claims for a session with their linked evidence records."""
    await get_session(db, session_id)
    stmt = (
        select(Claim)
        .options(selectinload(Claim.evidence_links))
        .where(Claim.session_id == session_id)
    )
    if aggregate_status:
        stmt = stmt.where(Claim.aggregate_status == aggregate_status)
    stmt = stmt.order_by(Claim.created_at.asc())
    return list((await db.execute(stmt)).scalars().all())
