"""Gemini-powered interactive report editor creating new validated report versions."""

import json
import logging
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ServiceUnavailableError
from app.db.models.evidence import Claim, Source
from app.db.models.output import Report
from app.providers.llm import LLMProvider
from app.schemas.report import (
    EditReportResponse,
    LLMReportEditDraft,
    ReportBlockSchema,
    ReportResponse,
    ReportSectionSchema,
)
from app.services.report_generation import get_latest_report, render_report_markdown

logger = logging.getLogger("app.services.report_edit")

REPORT_EDIT_PROMPT_VERSION = "report_edit_gemini.v1"

REPORT_EDIT_SYSTEM_PROMPT = """You are an expert research report editor for Veritas Research.
The user wants to alter an existing evidence-grounded research report per their instruction.

Rules:
1. Follow the user's instruction faithfully — rewrite tone, shorten, expand, restructure, add
   takeaways or bullet-like sections, reorder/merge/remove/rename sections, simplify language,
   or emphasize specific aspects as requested.
2. NEVER fabricate new papers, authors, URLs, statistics, DOIs, or fake citations.
3. Preserve existing `claim_id` and `source_ids` whenever a block retains a factual claim from the
   original report. If you add a new synthesis/summary/takeaway paragraph not tied to a single
   claim_id, set `block_type` to `"paragraph"`, `claim_id` to `null`, and only list `source_ids`
   that already appear in the original report.
4. Allowed section `kind` values:
   "executive_summary", "scope_method", "findings", "agreements_disagreements",
   "gaps_limitations", "conclusion".
5. Return ONLY valid JSON matching the requested schema, including a concise 1-sentence
   `edit_summary` explaining what you changed.
"""


def _extract_json_object(raw: str) -> str:
    stripped = raw.strip()
    if stripped.startswith("```"):
        lines = stripped.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        stripped = "\n".join(lines).strip()
    return stripped


def _parse_uuid_safe(raw: str | None) -> UUID | None:
    if not raw or not isinstance(raw, str):
        return None
    try:
        return UUID(raw.strip())
    except ValueError:
        return None


async def edit_report_with_ai(
    db: AsyncSession,
    *,
    session_id: UUID,
    instruction: str,
    llm_provider: LLMProvider,
) -> EditReportResponse:
    """Apply a user's editing instruction via Gemini and persist a new Report version."""
    latest = await get_latest_report(db, session_id=session_id)

    claim_rows = list(
        (await db.execute(select(Claim).where(Claim.session_id == session_id))).scalars().all()
    )
    claim_by_id = {c.id: c for c in claim_rows}

    source_ids = set(
        (await db.execute(select(Source.id).where(Source.session_id == session_id)))
        .scalars()
        .all()
    )

    compact_report = {
        "title": latest.title,
        "research_question": latest.research_question,
        "sections": [
            {
                "kind": sec.kind,
                "title": sec.title,
                "blocks": [
                    {
                        "block_type": blk.block_type,
                        "text": blk.text,
                        "claim_id": str(blk.claim_id) if blk.claim_id else None,
                        "claim_status": blk.claim_status.value if blk.claim_status else None,
                        "source_ids": [str(sid) for sid in blk.source_ids],
                    }
                    for blk in sec.blocks
                ],
            }
            for sec in latest.sections
        ],
        "references": [
            {
                "source_id": str(ref.source_id),
                "citation_key": ref.citation_key,
                "title": ref.title,
            }
            for ref in latest.references
        ],
    }

    user_prompt = (
        f"CURRENT REPORT (JSON):\n{json.dumps(compact_report, ensure_ascii=False)}\n\n"
        f"USER EDIT INSTRUCTION:\n{instruction.strip()}\n\n"
        "Apply the requested edit and return the updated full report JSON with an edit_summary."
    )

    response = await llm_provider.generate_json(
        system_prompt=REPORT_EDIT_SYSTEM_PROMPT,
        user_prompt=user_prompt,
        json_schema=LLMReportEditDraft.model_json_schema(),
        temperature=0.3,
    )

    try:
        parsed = json.loads(_extract_json_object(response.text))
        draft = LLMReportEditDraft.model_validate(parsed)
    except Exception as exc:
        logger.warning(
            "report_edit.malformed_output",
            extra={"session_id": str(session_id), "error_type": type(exc).__name__},
        )
        raise ServiceUnavailableError(
            message="The AI editor returned an invalid report structure. Please try again.",
            code="report_edit_malformed",
        ) from exc

    new_sections: list[ReportSectionSchema] = []
    block_counter = 1
    for s_idx, sec in enumerate(draft.sections, start=1):
        new_blocks: list[ReportBlockSchema] = []
        for blk in sec.blocks:
            text = (blk.text or "").strip()
            if not text:
                continue
            valid_src_ids = [
                sid
                for raw_sid in blk.source_ids
                if (sid := _parse_uuid_safe(raw_sid)) is not None and sid in source_ids
            ]
            # Deduplicate preserving order
            valid_src_ids = list(dict.fromkeys(valid_src_ids))

            parsed_claim_id = _parse_uuid_safe(blk.claim_id)
            if (
                blk.block_type == "claim"
                and parsed_claim_id is not None
                and parsed_claim_id in claim_by_id
            ):
                claim = claim_by_id[parsed_claim_id]
                new_blocks.append(
                    ReportBlockSchema(
                        id=f"blk_edit_{block_counter}",
                        block_type="claim",
                        text=text,
                        claim_id=claim.id,
                        claim_status=claim.aggregate_status,
                        source_ids=valid_src_ids,
                        sub_question_id=claim.sub_question_id,
                    )
                )
            else:
                new_blocks.append(
                    ReportBlockSchema(
                        id=f"blk_edit_{block_counter}",
                        block_type="paragraph",
                        text=text,
                        claim_id=None,
                        claim_status=None,
                        source_ids=valid_src_ids,
                        sub_question_id=None,
                    )
                )
            block_counter += 1

        if new_blocks:
            new_sections.append(
                ReportSectionSchema(
                    id=f"sec_edit_{s_idx}",
                    kind=sec.kind,
                    title=sec.title.strip() or f"Section {s_idx}",
                    blocks=new_blocks,
                )
            )

    if not new_sections:
        raise ServiceUnavailableError(
            message="The AI editor returned an empty report. Please try a different instruction.",
            code="report_edit_empty",
        )

    new_title = draft.title.strip() or latest.title
    edit_summary = draft.edit_summary.strip() or "Applied your requested edits to the report."
    generated_at = datetime.now(UTC)

    markdown = render_report_markdown(
        title=new_title,
        research_question=latest.research_question,
        sections=new_sections,
        references=latest.references,
        generated_at=generated_at,
    )

    max_version = (
        await db.execute(select(func.max(Report.version)).where(Report.session_id == session_id))
    ).scalar_one_or_none()
    next_version = int(max_version or 0) + 1

    structured_payload = {
        "title": new_title,
        "research_question": latest.research_question,
        "sections": [sec.model_dump(mode="json") for sec in new_sections],
        "references": [ref.model_dump(mode="json") for ref in latest.references],
    }

    report = Report(
        session_id=session_id,
        version=next_version,
        content_markdown=markdown,
        structured_content=structured_payload,
        model_name=response.model_name,
        prompt_version=REPORT_EDIT_PROMPT_VERSION,
        generated_at=generated_at,
    )
    db.add(report)
    await db.commit()
    await db.refresh(report)

    return EditReportResponse(
        report=ReportResponse(
            id=report.id,
            session_id=session_id,
            title=new_title,
            research_question=latest.research_question,
            version=report.version,
            generated_at=report.generated_at,
            sections=new_sections,
            references=latest.references,
            markdown_fallback=markdown,
            model_name=report.model_name,
            prompt_version=report.prompt_version,
        ),
        edit_summary=edit_summary,
    )
