"""Structured evidence report builder with strict same-session ID validation & versioning."""

import logging
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.enums import (
    AggregateClaimStatus,
    EventType,
    SourceAccessStatus,
)
from app.core.errors import NotFoundError, ValidationAppError
from app.db.models.evidence import Claim, Source, SourcePassage
from app.db.models.output import Report
from app.db.models.session import ResearchPlan
from app.schemas.gap import GapSearchSummary
from app.schemas.report import (
    ReportBlockSchema,
    ReportReferenceSchema,
    ReportResponse,
    ReportSectionSchema,
)
from app.services.event_publisher import publish_event
from app.services.sessions import get_session

logger = logging.getLogger("app.services.report_generation")

REPORT_PROMPT_VERSION = "report_deterministic.v1"


def _extract_providers(source: Source) -> list[str]:
    meta = source.provider_metadata or {}
    providers = meta.get("providers")
    if isinstance(providers, list):
        return [str(p) for p in providers if p]
    if isinstance(meta.get("provider"), str) and meta["provider"]:
        return [meta["provider"]]
    return []


def validate_report_references(
    sections: list[ReportSectionSchema],
    *,
    allowed_claim_ids: set[UUID],
    allowed_source_ids: set[UUID],
) -> None:
    """Reject any report block citing a claim or source outside the current session."""
    for section in sections:
        for block in section.blocks:
            if block.block_type == "claim":
                if block.claim_id is None:
                    raise ValidationAppError(
                        message=f"Claim block '{block.id}' is missing a claim_id.",
                        code="missing_claim_id",
                    )
                if block.claim_id not in allowed_claim_ids:
                    raise ValidationAppError(
                        message=f"Report block '{block.id}' references invalid claim_id "
                        f"'{block.claim_id}'.",
                        code="invalid_report_claim_id",
                    )
            for src_id in block.source_ids:
                if src_id not in allowed_source_ids:
                    raise ValidationAppError(
                        message=f"Report block '{block.id}' references invalid source_id "
                        f"'{src_id}'.",
                        code="invalid_report_source_id",
                    )


def render_report_markdown(
    *,
    title: str,
    research_question: str,
    sections: list[ReportSectionSchema],
    references: list[ReportReferenceSchema],
    generated_at: datetime,
) -> str:
    """Render a consistent Markdown fallback directly from the validated structured blocks."""
    lines = [
        f"# {title}",
        "",
        f"> **Research question:** {research_question}",
        f"> **Generated:** {generated_at.isoformat()}",
        "",
        "_Note: Verification statuses describe collected source passages only, "
        "not universal truth or complete literature coverage._",
        "",
    ]

    ref_key_by_id = {ref.source_id: ref.citation_key for ref in references}

    for section in sections:
        lines.append(f"## {section.title}")
        lines.append("")
        for block in section.blocks:
            if block.block_type == "claim" and block.claim_id is not None:
                status_tag = f"[{block.claim_status.value}] " if block.claim_status else ""
                cites = " ".join(ref_key_by_id.get(sid, f"[{sid}]") for sid in block.source_ids)
                cite_suffix = f" {cites}" if cites else ""
                lines.append(f"- {status_tag}{block.text}{cite_suffix} (`{block.claim_id}`)")
            else:
                lines.append(block.text)
            lines.append("")

    lines.append("## References")
    lines.append("")
    if not references:
        lines.append("No sources were collected for this session.")
    else:
        for ref in references:
            authors = ", ".join(ref.authors) if ref.authors else "Authors unavailable"
            pub_date = ref.publication_date.isoformat() if ref.publication_date else "n.d."
            access_note = (
                " — **Abstract only: full paper not checked**"
                if ref.access_status == SourceAccessStatus.ABSTRACT_ONLY
                else ""
            )
            lines.append(
                f"- **{ref.citation_key}** {ref.title}. {authors} ({pub_date}). "
                f"Access: `{ref.access_status.value}`{access_note}. {ref.canonical_url}"
            )
    lines.append("")
    return "\n".join(lines)


async def generate_and_persist_report(
    db: AsyncSession,
    *,
    session_id: UUID,
    gap_summary: GapSearchSummary | None = None,
    model_name: str = "deterministic-builder",
) -> ReportResponse:
    """Build, validate, version, and persist a structured evidence report for one session."""
    session = await get_session(db, session_id)

    sources = list(
        (
            await db.execute(
                select(Source)
                .where(Source.session_id == session_id)
                .order_by(Source.created_at.asc())
            )
        )
        .scalars()
        .all()
    )
    passages = list(
        (
            await db.execute(
                select(SourcePassage).where(SourcePassage.session_id == session_id)
            )
        )
        .scalars()
        .all()
    )
    claims = list(
        (
            await db.execute(
                select(Claim)
                .options(selectinload(Claim.evidence_links))
                .where(Claim.session_id == session_id)
                .order_by(Claim.created_at.asc())
            )
        )
        .scalars()
        .all()
    )
    latest_plan = (
        await db.execute(
            select(ResearchPlan)
            .where(ResearchPlan.session_id == session_id)
            .order_by(ResearchPlan.version.desc())
        )
    ).scalars().first()

    passage_to_source = {p.id: p.source_id for p in passages}
    references = [
        ReportReferenceSchema(
            source_id=src.id,
            citation_key=f"[{idx}]",
            title=src.title,
            authors=list(src.authors or []),
            publication_date=src.publication_date,
            venue=src.venue,
            canonical_url=src.canonical_url,
            access_status=src.access_status,
            providers=_extract_providers(src),
        )
        for idx, src in enumerate(sources, start=1)
    ]

    allowed_claim_ids = {c.id for c in claims}
    allowed_source_ids = {s.id for s in sources}

    def _claim_block(block_id: str, claim: Claim) -> ReportBlockSchema:
        src_ids = list(
            dict.fromkeys(
                passage_to_source[link.passage_id]
                for link in claim.evidence_links
                if link.passage_id in passage_to_source
            )
        )
        qual_suffix = (
            f" Qualifications: {'; '.join(claim.qualifications)}."
            if claim.qualifications
            else ""
        )
        return ReportBlockSchema(
            id=block_id,
            block_type="claim",
            text=f"{claim.claim_text}{qual_suffix}",
            claim_id=claim.id,
            claim_status=claim.aggregate_status,
            source_ids=src_ids,
            sub_question_id=claim.sub_question_id,
        )

    supported = [c for c in claims if c.aggregate_status == AggregateClaimStatus.SUPPORTED]
    contradicted = [c for c in claims if c.aggregate_status == AggregateClaimStatus.CONTRADICTED]
    disputed = [c for c in claims if c.aggregate_status == AggregateClaimStatus.DISPUTED]
    unsupported = [c for c in claims if c.aggregate_status == AggregateClaimStatus.UNSUPPORTED]
    needs_review = [c for c in claims if c.aggregate_status == AggregateClaimStatus.NEEDS_REVIEW]

    abstract_only_count = sum(
        1 for s in sources if s.access_status == SourceAccessStatus.ABSTRACT_ONLY
    )
    metadata_only_count = sum(
        1 for s in sources if s.access_status == SourceAccessStatus.METADATA_ONLY
    )

    sections: list[ReportSectionSchema] = [
        ReportSectionSchema(
            id="sec_exec",
            kind="executive_summary",
            title="Executive summary",
            blocks=[
                ReportBlockSchema(
                    id="blk_exec_1",
                    block_type="paragraph",
                    text=(
                        f"This report synthesizes {len(claims)} extracted claim(s) across "
                        f"{len(sources)} collected source(s): {len(supported)} supported, "
                        f"{len(disputed)} disputed, {len(contradicted)} contradicted, "
                        f"{len(unsupported)} unsupported, and {len(needs_review)} needing review. "
                        f"Statuses reflect collected passages only, not universal truth."
                    ),
                )
            ],
        ),
        ReportSectionSchema(
            id="sec_scope",
            kind="scope_method",
            title="Scope & verification method",
            blocks=[
                ReportBlockSchema(
                    id="blk_scope_1",
                    block_type="paragraph",
                    text=(
                        f"Plan version: v{latest_plan.version if latest_plan else 0}. "
                        f"Sources collected: {len(sources)} ({abstract_only_count} abstract-only, "
                        f"{metadata_only_count} metadata-only). Every factual claim block below "
                        f"links strictly by stable claim_id to the stored passages checked by "
                        f"the verifier."
                    ),
                )
            ],
        ),
    ]

    finding_claims = [*supported, *contradicted, *unsupported]
    finding_blocks: list[ReportBlockSchema] = (
        [_claim_block(f"blk_find_{idx}", c) for idx, c in enumerate(finding_claims, start=1)]
        if finding_claims
        else [
            ReportBlockSchema(
                id="blk_find_empty",
                block_type="paragraph",
                text=(
                    "No verified supported, contradicted, or unsupported claims are available yet."
                ),
            )
        ]
    )
    sections.append(
        ReportSectionSchema(
            id="sec_findings",
            kind="findings",
            title="Key findings",
            blocks=finding_blocks,
        )
    )

    agreement_blocks: list[ReportBlockSchema] = (
        [_claim_block(f"blk_dis_{idx}", c) for idx, c in enumerate(disputed, start=1)]
        if disputed
        else [
            ReportBlockSchema(
                id="blk_dis_none",
                block_type="paragraph",
                text="No directly disputed claims were flagged in the collected evidence set.",
            )
        ]
    )
    sections.append(
        ReportSectionSchema(
            id="sec_agreements",
            kind="agreements_disagreements",
            title="Agreements & disagreements",
            blocks=agreement_blocks,
        )
    )

    gap_blocks: list[ReportBlockSchema] = []
    if gap_summary is not None:
        unresolved_count = sum(1 for g in gap_summary.gaps if g.status == "unresolved")
        gap_blocks.append(
            ReportBlockSchema(
                id="blk_gap_summary",
                block_type="paragraph",
                text=(
                    f"Gap search ran: {'yes' if gap_summary.ran else 'no'} "
                    f"({gap_summary.rounds_completed}/{gap_summary.max_rounds} follow-up rounds). "
                    f"Unresolved gaps: {unresolved_count}. Stop reason: "
                    f"{gap_summary.stop_reason or 'n/a'}."
                ),
            )
        )
    if abstract_only_count > 0 or metadata_only_count > 0:
        gap_blocks.append(
            ReportBlockSchema(
                id="blk_gap_access",
                block_type="paragraph",
                text=(
                    f"Source access limitation: {abstract_only_count} source(s) were accessible "
                    f"only at the abstract level and {metadata_only_count} at the metadata level."
                ),
            )
        )
    for idx, claim in enumerate(needs_review, start=1):
        gap_blocks.append(_claim_block(f"blk_gap_claim_{idx}", claim))
    if not gap_blocks:
        gap_blocks.append(
            ReportBlockSchema(
                id="blk_gap_note",
                block_type="paragraph",
                text=(
                    "Research is bounded to collected sources and does not guarantee complete "
                    "literature coverage."
                ),
            )
        )
    sections.append(
        ReportSectionSchema(
            id="sec_gaps",
            kind="gaps_limitations",
            title="Evidence gaps & limitations",
            blocks=gap_blocks,
        )
    )

    sections.append(
        ReportSectionSchema(
            id="sec_conclusion",
            kind="conclusion",
            title="Conclusion",
            blocks=[
                ReportBlockSchema(
                    id="blk_conc_1",
                    block_type="paragraph",
                    text=(
                        "System synthesis: interpret all findings together with their verification "
                        "status badges, qualifications, and source-access caveats. Inspect "
                        "individual claims above to verify the exact underlying passages."
                    ),
                )
            ],
        )
    )

    validate_report_references(
        sections,
        allowed_claim_ids=allowed_claim_ids,
        allowed_source_ids=allowed_source_ids,
    )

    generated_at = datetime.now(UTC)
    title = f"Evidence Report: {session.research_question[:120]}"
    markdown = render_report_markdown(
        title=title,
        research_question=session.research_question,
        sections=sections,
        references=references,
        generated_at=generated_at,
    )

    max_version = (
        await db.execute(select(func.max(Report.version)).where(Report.session_id == session_id))
    ).scalar_one_or_none()
    next_version = int(max_version or 0) + 1

    structured_payload = {
        "title": title,
        "research_question": session.research_question,
        "sections": [sec.model_dump(mode="json") for sec in sections],
        "references": [ref.model_dump(mode="json") for ref in references],
    }

    report = Report(
        session_id=session_id,
        version=next_version,
        content_markdown=markdown,
        structured_content=structured_payload,
        model_name=model_name,
        prompt_version=REPORT_PROMPT_VERSION,
        generated_at=generated_at,
    )
    db.add(report)
    await db.flush()

    await publish_event(
        db,
        session_id=session_id,
        event_type=EventType.REPORT_GENERATED,
        payload={
            "report_id": str(report.id),
            "version": next_version,
            "claim_count": len(claims),
            "source_count": len(sources),
        },
    )
    await db.commit()

    return ReportResponse(
        id=report.id,
        session_id=session_id,
        title=title,
        research_question=session.research_question,
        version=next_version,
        generated_at=report.generated_at,
        sections=sections,
        references=references,
        markdown_fallback=markdown,
        model_name=model_name,
        prompt_version=REPORT_PROMPT_VERSION,
    )


async def get_latest_report(db: AsyncSession, *, session_id: UUID) -> ReportResponse:
    """Fetch the latest versioned structured report for a session or raise 404."""
    session = await get_session(db, session_id)
    report = (
        await db.execute(
            select(Report)
            .where(Report.session_id == session_id)
            .order_by(Report.version.desc())
        )
    ).scalars().first()
    if report is None:
        raise NotFoundError(f"No report has been generated yet for session '{session_id}'.")

    payload = report.structured_content or {}
    sections = [ReportSectionSchema.model_validate(s) for s in payload.get("sections", [])]
    references = [ReportReferenceSchema.model_validate(r) for r in payload.get("references", [])]
    return ReportResponse(
        id=report.id,
        session_id=session_id,
        title=str(payload.get("title") or f"Evidence Report: {session.research_question[:120]}"),
        research_question=str(payload.get("research_question") or session.research_question),
        version=report.version,
        generated_at=report.generated_at,
        sections=sections,
        references=references,
        markdown_fallback=report.content_markdown,
        model_name=report.model_name,
        prompt_version=report.prompt_version,
    )
