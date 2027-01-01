"""Pydantic request and response schemas for research session lifecycle."""

from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.enums import MAX_GAP_SEARCH_ROUNDS, SessionStatus

SourceTypePreference = Literal["academic", "web"]

MIN_QUESTION_LENGTH = 10
MAX_QUESTION_LENGTH = 2000


class ResearchScopeConfig(BaseModel):
    """User-configurable scope bounds for a research session."""

    date_from: date | None = None
    date_to: date | None = None
    source_types: list[SourceTypePreference] = Field(
        default_factory=lambda: ["academic", "web"],
        min_length=1,
    )
    max_sources: int = Field(default=30, ge=1, le=100)
    max_gap_search_rounds: int = Field(
        default=MAX_GAP_SEARCH_ROUNDS, ge=0, le=MAX_GAP_SEARCH_ROUNDS
    )

    @field_validator("source_types")
    @classmethod
    def _deduplicate_source_types(
        cls, value: list[SourceTypePreference]
    ) -> list[SourceTypePreference]:
        deduped = list(dict.fromkeys(value))
        if not deduped:
            raise ValueError("At least one source type must be selected.")
        return deduped

    @model_validator(mode="after")
    def _validate_date_range(self) -> "ResearchScopeConfig":
        if (
            self.date_from is not None
            and self.date_to is not None
            and self.date_from > self.date_to
        ):
            raise ValueError("date_from cannot be later than date_to.")
        return self


class CreateSessionRequest(BaseModel):
    """Payload accepted by POST /api/v1/sessions."""

    research_question: str = Field(
        ..., min_length=MIN_QUESTION_LENGTH, max_length=MAX_QUESTION_LENGTH
    )
    scope: ResearchScopeConfig = Field(default_factory=ResearchScopeConfig)

    @field_validator("research_question", mode="before")
    @classmethod
    def _strip_question(cls, value: object) -> object:
        if isinstance(value, str):
            return " ".join(value.split())
        return value


class ResearchSessionResponse(BaseModel):
    """Session representation aligned with `frontend/src/types/session.ts`."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    research_question: str
    status: SessionStatus
    scope_config: ResearchScopeConfig
    current_stage: str | None
    error_summary: str | None
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None
