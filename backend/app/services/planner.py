"""Research planning, versioning, and approval-gate service.

This service never invokes search providers directly. Full source search can only
begin after a persisted plan passes explicit user approval.
"""

import asyncio
import json
import logging
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.enums import EventType, SessionStatus, SubQuestionStatus
from app.core.errors import ConflictError, NotFoundError, ValidationAppError
from app.db.models.session import ResearchPlan, ResearchSession, SubQuestion
from app.prompts.planner import (
    PLANNER_PROMPT_VERSION,
    PLANNER_SYSTEM_PROMPT,
    build_planner_repair_prompt,
    build_planner_user_prompt,
)
from app.providers.llm import LLMProvider
from app.schemas.plan import (
    ApprovePlanRequest,
    ApprovePlanResponse,
    GeneratedPlanSchema,
    ResearchPlanResponse,
    SubQuestionResponse,
    UpdatePlanRequest,
)
from app.schemas.session import ResearchSessionResponse
from app.services.event_publisher import publish_event
from app.services.sessions import get_session
from app.services.state_machine import claim_workflow_run, transition_session_status

logger = logging.getLogger("app.services.planner")


def _extract_json_object(raw_text: str) -> str:
    """Strip accidental Markdown code fences around JSON output when present."""
    stripped = raw_text.strip()
    if stripped.startswith("```"):
        lines = stripped.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        return "\n".join(lines).strip()
    return stripped


def _parse_and_validate_plan(raw_text: str) -> GeneratedPlanSchema:
    cleaned = _extract_json_object(raw_text)
    parsed = json.loads(cleaned)
    return GeneratedPlanSchema.model_validate(parsed)


async def generate_plan_draft(
    *,
    research_question: str,
    scope_config: dict[str, Any],
    llm_provider: LLMProvider,
) -> tuple[GeneratedPlanSchema, str]:
    """Generate and validate a research plan with at most one bounded repair attempt."""
    schema = GeneratedPlanSchema.model_json_schema()
    user_prompt = build_planner_user_prompt(research_question, scope_config)

    first_response = await llm_provider.generate_json(
        system_prompt=PLANNER_SYSTEM_PROMPT,
        user_prompt=user_prompt,
        json_schema=schema,
        temperature=0.2,
    )

    try:
        plan = _parse_and_validate_plan(first_response.text)
        return plan, first_response.model_name
    except (json.JSONDecodeError, ValidationError, ValueError) as first_error:
        logger.warning(
            "planner.validation_failed_retrying_once",
            extra={"error_type": type(first_error).__name__},
        )
        repair_prompt = build_planner_repair_prompt(
            research_question=research_question,
            previous_output=first_response.text,
            validation_error=str(first_error),
        )
        repair_response = await llm_provider.generate_json(
            system_prompt=PLANNER_SYSTEM_PROMPT,
            user_prompt=repair_prompt,
            json_schema=schema,
            temperature=0.0,
        )
        try:
            plan = _parse_and_validate_plan(repair_response.text)
            return plan, repair_response.model_name
        except (json.JSONDecodeError, ValidationError, ValueError) as second_error:
            logger.error(
                "planner.validation_failed_after_repair",
                extra={"error_type": type(second_error).__name__},
            )
            raise ValidationAppError(
                message=(
                    "The planner could not produce a valid research plan with 3 to 8 "
                    "sub-questions. Please retry."
                ),
                code="invalid_generated_plan",
            ) from second_error


async def _get_latest_plan(db: AsyncSession, session_id: UUID) -> ResearchPlan | None:
    stmt = (
        select(ResearchPlan)
        .options(selectinload(ResearchPlan.sub_questions))
        .where(ResearchPlan.session_id == session_id)
        .order_by(ResearchPlan.version.desc())
        .limit(1)
    )
    return (await db.execute(stmt)).scalar_one_or_none()


def serialize_plan(plan: ResearchPlan, session: ResearchSession) -> ResearchPlanResponse:
    """Convert persisted ResearchPlan + SubQuestion rows to ResearchPlanResponse."""
    meta = plan.plan_json or {}
    sub_question_meta = meta.get("sub_question_source_types", {})
    default_source_types = session.scope_config.get("source_types") or ["academic", "web"]

    ordered_questions = sorted(plan.sub_questions, key=lambda sq: sq.display_order)
    sub_responses = [
        SubQuestionResponse(
            id=sq.id,
            question=sq.question,
            search_queries=list(sq.search_queries or []),
            source_types=list(
                sub_question_meta.get(str(sq.id))
                or sub_question_meta.get(str(sq.display_order))
                or default_source_types
            ),
            inclusion_criteria=list(sq.inclusion_criteria or []),
            exclusion_criteria=list(sq.exclusion_criteria or []),
            display_order=sq.display_order,
            status=sq.status,
        )
        for sq in ordered_questions
    ]

    return ResearchPlanResponse(
        id=plan.id,
        session_id=plan.session_id,
        version=plan.version,
        research_question=meta.get("research_question", session.research_question),
        scope_assumptions=list(meta.get("scope_assumptions", [])),
        ambiguities=list(meta.get("ambiguities", [])),
        comparison_dimensions=list(meta.get("comparison_dimensions", [])),
        sub_questions=sub_responses,
        model_name=plan.model_name,
        prompt_version=plan.prompt_version,
        approved_at=plan.approved_at,
        created_at=plan.created_at,
        updated_at=plan.updated_at,
    )


async def _persist_plan_version(
    db: AsyncSession,
    *,
    session: ResearchSession,
    version: int,
    research_question: str,
    scope_assumptions: list[str],
    ambiguities: list[str],
    comparison_dimensions: list[str],
    sub_questions_input: list[Any],
    model_name: str | None,
    prompt_version: str | None,
) -> ResearchPlan:
    source_types_by_order = {
        str(idx): list(item.source_types) for idx, item in enumerate(sub_questions_input)
    }
    plan_json = {
        "research_question": research_question,
        "scope_assumptions": list(scope_assumptions),
        "ambiguities": list(ambiguities),
        "comparison_dimensions": list(comparison_dimensions),
        "sub_question_source_types": source_types_by_order,
    }

    plan = ResearchPlan(
        session_id=session.id,
        version=version,
        plan_json=plan_json,
        model_name=model_name,
        prompt_version=prompt_version,
    )
    db.add(plan)
    await db.flush()

    for idx, item in enumerate(sub_questions_input):
        db.add(
            SubQuestion(
                plan_id=plan.id,
                question=item.question,
                search_queries=list(item.search_queries),
                inclusion_criteria=list(item.inclusion_criteria),
                exclusion_criteria=list(item.exclusion_criteria),
                display_order=idx,
                status=SubQuestionStatus.PENDING,
            )
        )
    await db.flush()

    stmt = (
        select(ResearchPlan)
        .options(selectinload(ResearchPlan.sub_questions))
        .where(ResearchPlan.id == plan.id)
    )
    return (await db.execute(stmt)).scalar_one()


_PLAN_LOCKS: dict[UUID, asyncio.Lock] = {}


def _get_plan_lock(session_id: UUID) -> asyncio.Lock:
    lock = _PLAN_LOCKS.get(session_id)
    if lock is None:
        lock = asyncio.Lock()
        _PLAN_LOCKS[session_id] = lock
    return lock


async def get_or_generate_plan(
    db: AsyncSession,
    *,
    session_id: UUID,
    llm_provider_factory,
) -> ResearchPlanResponse:
    """Return the latest persisted plan, or generate v1 when the session is in draft/planning."""
    session = await get_session(db, session_id)
    existing = await _get_latest_plan(db, session_id)
    if existing is not None:
        return serialize_plan(existing, session)

    async with _get_plan_lock(session_id):
        # Re-check after acquiring lock so concurrent requests (e.g. React StrictMode)
        # reuse the freshly generated v1 instead of double-calling the LLM.
        await db.refresh(session)
        existing = await _get_latest_plan(db, session_id)
        if existing is not None:
            return serialize_plan(existing, session)

        if session.status not in {SessionStatus.DRAFT, SessionStatus.PLANNING}:
            raise NotFoundError(f"No research plan exists for session '{session_id}'.")

        # Resolve provider before mutating state so missing API keys leave session in draft.
        llm_provider: LLMProvider = llm_provider_factory()

        if session.status == SessionStatus.DRAFT:
            transition_session_status(session, SessionStatus.PLANNING, current_stage="planning")
            await db.commit()

        try:
            draft, model_name = await generate_plan_draft(
                research_question=session.research_question,
                scope_config=session.scope_config,
                llm_provider=llm_provider,
            )
        except Exception:
            # Leave session recoverable in planning state rather than trapping it half-finished.
            await db.rollback()
            raise

        try:
            plan = await _persist_plan_version(
                db,
                session=session,
                version=1,
                research_question=session.research_question,
                scope_assumptions=draft.scope_assumptions,
                ambiguities=draft.ambiguities,
                comparison_dimensions=draft.comparison_dimensions,
                sub_questions_input=draft.sub_questions,
                model_name=model_name,
                prompt_version=PLANNER_PROMPT_VERSION,
            )
            transition_session_status(
                session, SessionStatus.AWAITING_APPROVAL, current_stage="awaiting_approval"
            )
            await publish_event(
                db,
                session_id=session.id,
                event_type=EventType.PLAN_GENERATED,
                payload={
                    "plan_id": str(plan.id),
                    "version": plan.version,
                    "sub_question_count": len(plan.sub_questions),
                    "model_name": model_name,
                    "prompt_version": PLANNER_PROMPT_VERSION,
                },
            )
            await db.commit()
            return serialize_plan(plan, session)
        except IntegrityError:
            await db.rollback()
            winner = await _get_latest_plan(db, session_id)
            if winner is not None:
                fresh_session = await get_session(db, session_id)
                return serialize_plan(winner, fresh_session)
            raise


async def update_plan(
    db: AsyncSession,
    *,
    session_id: UUID,
    payload: UpdatePlanRequest,
) -> ResearchPlanResponse:
    """Save user edits as a new versioned plan while preserving earlier versions."""
    session = await get_session(db, session_id)
    if session.status != SessionStatus.AWAITING_APPROVAL:
        raise ConflictError(
            message=(
                f"Research plan cannot be edited while session is in '{session.status.value}' "
                "status."
            ),
            code="plan_not_editable",
        )

    latest = await _get_latest_plan(db, session_id)
    if latest is None:
        raise NotFoundError(f"No research plan exists for session '{session_id}'.")

    new_version = latest.version + 1
    updated_plan = await _persist_plan_version(
        db,
        session=session,
        version=new_version,
        research_question=session.research_question,
        scope_assumptions=payload.scope_assumptions,
        ambiguities=payload.ambiguities,
        comparison_dimensions=payload.comparison_dimensions,
        sub_questions_input=payload.sub_questions,
        model_name=latest.model_name,
        prompt_version=latest.prompt_version,
    )
    session.updated_at = datetime.now(UTC)
    await db.commit()
    return serialize_plan(updated_plan, session)


async def approve_plan(
    db: AsyncSession,
    *,
    session_id: UUID,
    payload: ApprovePlanRequest,
) -> ApprovePlanResponse:
    """Approve the latest plan version and claim the session workflow run (no search here)."""
    session = await get_session(db, session_id)
    latest = await _get_latest_plan(db, session_id)
    if latest is None:
        raise ConflictError(
            message="A research plan must be generated before approval.",
            code="plan_not_found",
        )

    if payload.expected_version is not None and latest.version != payload.expected_version:
        raise ConflictError(
            message=(
                f"Plan version mismatch: expected version {payload.expected_version}, "
                f"but latest version is {latest.version}."
            ),
            code="plan_version_conflict",
        )

    if not (3 <= len(latest.sub_questions) <= 8):
        raise ValidationAppError(
            message="Approved research plans must contain between 3 and 8 sub-questions.",
            code="invalid_plan",
        )

    run_id = claim_workflow_run(session)
    approved_at = datetime.now(UTC)
    latest.approved_at = approved_at
    latest.updated_at = approved_at

    await publish_event(
        db,
        session_id=session.id,
        event_type=EventType.PLAN_APPROVED,
        payload={
            "plan_id": str(latest.id),
            "version": latest.version,
            "run_id": str(run_id),
            "sub_question_count": len(latest.sub_questions),
        },
    )
    await db.commit()
    await db.refresh(session)

    return ApprovePlanResponse(
        plan=serialize_plan(latest, session),
        session=ResearchSessionResponse.model_validate(session),
        run_id=run_id,
    )
