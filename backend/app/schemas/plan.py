"""Pydantic schemas for research plans, sub-questions, editing, and approval."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.enums import SubQuestionStatus
from app.schemas.session import ResearchSessionResponse, SourceTypePreference

MIN_SUB_QUESTIONS = 3
MAX_SUB_QUESTIONS = 8
MIN_SEARCH_QUERIES = 1
MAX_SEARCH_QUERIES = 6


def _clean_string_list(values: list[str], *, field_name: str, allow_empty: bool) -> list[str]:
    cleaned: list[str] = []
    seen: set[str] = set()
    for item in values:
        normalized = " ".join(item.split())
        if not normalized:
            continue
        key = normalized.lower()
        if key not in seen:
            seen.add(key)
            cleaned.append(normalized)
    if not allow_empty and not cleaned:
        raise ValueError(f"{field_name} must contain at least one non-empty entry.")
    return cleaned


class SubQuestionInput(BaseModel):
    """Sub-question schema shared between LLM generation and user edits."""

    question: str = Field(..., min_length=8, max_length=500)
    search_queries: list[str] = Field(
        ...,
        min_length=MIN_SEARCH_QUERIES,
        max_length=MAX_SEARCH_QUERIES,
    )
    source_types: list[SourceTypePreference] = Field(
        default_factory=lambda: ["academic", "web"],
        min_length=1,
    )
    inclusion_criteria: list[str] = Field(default_factory=list, max_length=10)
    exclusion_criteria: list[str] = Field(default_factory=list, max_length=10)

    @field_validator("question", mode="before")
    @classmethod
    def _strip_question(cls, value: object) -> object:
        if isinstance(value, str):
            return " ".join(value.split())
        return value

    @field_validator("search_queries")
    @classmethod
    def _clean_queries(cls, value: list[str]) -> list[str]:
        return _clean_string_list(value, field_name="search_queries", allow_empty=False)

    @field_validator("source_types")
    @classmethod
    def _dedupe_source_types(
        cls, value: list[SourceTypePreference]
    ) -> list[SourceTypePreference]:
        deduped = list(dict.fromkeys(value))
        if not deduped:
            raise ValueError("At least one source type must be selected.")
        return deduped

    @field_validator("inclusion_criteria", "exclusion_criteria")
    @classmethod
    def _clean_criteria(cls, value: list[str]) -> list[str]:
        return _clean_string_list(value, field_name="criteria", allow_empty=True)


class GeneratedPlanSchema(BaseModel):
    """Schema-validated output produced by the planner LLM."""

    research_question: str = Field(..., min_length=10, max_length=2000)
    scope_assumptions: list[str] = Field(default_factory=list, max_length=12)
    ambiguities: list[str] = Field(default_factory=list, max_length=10)
    comparison_dimensions: list[str] = Field(default_factory=list, max_length=10)
    sub_questions: list[SubQuestionInput] = Field(
        ...,
        min_length=MIN_SUB_QUESTIONS,
        max_length=MAX_SUB_QUESTIONS,
    )

    @field_validator("scope_assumptions", "ambiguities", "comparison_dimensions")
    @classmethod
    def _clean_lists(cls, value: list[str]) -> list[str]:
        return _clean_string_list(value, field_name="list", allow_empty=True)

    @field_validator("sub_questions")
    @classmethod
    def _reject_duplicate_questions(cls, value: list[SubQuestionInput]) -> list[SubQuestionInput]:
        seen: set[str] = set()
        for item in value:
            key = item.question.lower()
            if key in seen:
                raise ValueError("Sub-questions must not be duplicated.")
            seen.add(key)
        return value


class UpdatePlanRequest(BaseModel):
    """Payload accepted by PUT /api/v1/sessions/{session_id}/plan."""

    scope_assumptions: list[str] = Field(default_factory=list, max_length=12)
    ambiguities: list[str] = Field(default_factory=list, max_length=10)
    comparison_dimensions: list[str] = Field(default_factory=list, max_length=10)
    sub_questions: list[SubQuestionInput] = Field(
        ...,
        min_length=MIN_SUB_QUESTIONS,
        max_length=MAX_SUB_QUESTIONS,
    )

    @field_validator("scope_assumptions", "ambiguities", "comparison_dimensions")
    @classmethod
    def _clean_lists(cls, value: list[str]) -> list[str]:
        return _clean_string_list(value, field_name="list", allow_empty=True)

    @field_validator("sub_questions")
    @classmethod
    def _reject_duplicate_questions(cls, value: list[SubQuestionInput]) -> list[SubQuestionInput]:
        seen: set[str] = set()
        for item in value:
            key = item.question.lower()
            if key in seen:
                raise ValueError("Sub-questions must not be duplicated.")
            seen.add(key)
        return value


class ApprovePlanRequest(BaseModel):
    """Optional optimistic-concurrency payload for plan approval."""

    expected_version: int | None = Field(default=None, ge=1)


class SubQuestionResponse(BaseModel):
    """Persisted sub-question returned inside ResearchPlanResponse."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    question: str
    search_queries: list[str]
    source_types: list[SourceTypePreference]
    inclusion_criteria: list[str]
    exclusion_criteria: list[str]
    display_order: int
    status: SubQuestionStatus


class ResearchPlanResponse(BaseModel):
    """Structured persisted research plan version."""

    id: UUID
    session_id: UUID
    version: int
    research_question: str
    scope_assumptions: list[str]
    ambiguities: list[str]
    comparison_dimensions: list[str]
    sub_questions: list[SubQuestionResponse]
    model_name: str | None
    prompt_version: str | None
    approved_at: datetime | None
    created_at: datetime
    updated_at: datetime


class ApprovePlanResponse(BaseModel):
    """Response returned when a research plan is approved."""

    plan: ResearchPlanResponse
    session: ResearchSessionResponse
    run_id: UUID
