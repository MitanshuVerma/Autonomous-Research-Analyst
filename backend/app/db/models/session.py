"""SQLAlchemy ORM models for research sessions, plans, sub-questions, and events."""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import EventType, SessionStatus, SubQuestionStatus
from app.db.base import Base
from app.db.types import JSONBType, str_enum_type


def _utc_now() -> datetime:
    return datetime.now(UTC)


class ResearchSession(Base):
    """Top-level research investigation record."""

    __tablename__ = "research_sessions"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    research_question: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[SessionStatus] = mapped_column(
        str_enum_type(SessionStatus, name="session_status"),
        nullable=False,
        default=SessionStatus.DRAFT,
        index=True,
    )
    scope_config: Mapped[dict[str, Any]] = mapped_column(JSONBType, nullable=False, default=dict)
    current_stage: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Guards against duplicate workflow initiation across concurrent approve/start calls.
    active_run_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    cancel_requested_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now, index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now, onupdate=_utc_now
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    plans: Mapped[list["ResearchPlan"]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="ResearchPlan.version",
    )
    events: Mapped[list["WorkflowEvent"]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="WorkflowEvent.sequence_number",
    )


class ResearchPlan(Base):
    """Versioned structured research plan requiring explicit user approval."""

    __tablename__ = "research_plans"
    __table_args__ = (
        UniqueConstraint("session_id", "version", name="uq_research_plans_session_version"),
        CheckConstraint("version >= 1", name="version_positive"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    session_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("research_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    plan_json: Mapped[dict[str, Any]] = mapped_column(JSONBType, nullable=False, default=dict)
    model_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    prompt_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now, onupdate=_utc_now
    )

    session: Mapped[ResearchSession] = relationship(back_populates="plans")
    sub_questions: Mapped[list["SubQuestion"]] = relationship(
        back_populates="plan",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="SubQuestion.display_order",
    )


class SubQuestion(Base):
    """Focused research sub-question inside a versioned research plan."""

    __tablename__ = "sub_questions"
    __table_args__ = (CheckConstraint("display_order >= 0", name="display_order_non_negative"),)

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    plan_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("research_plans.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    question: Mapped[str] = mapped_column(Text, nullable=False)
    search_queries: Mapped[list[str]] = mapped_column(JSONBType, nullable=False, default=list)
    inclusion_criteria: Mapped[list[str]] = mapped_column(JSONBType, nullable=False, default=list)
    exclusion_criteria: Mapped[list[str]] = mapped_column(JSONBType, nullable=False, default=list)
    display_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[SubQuestionStatus] = mapped_column(
        str_enum_type(SubQuestionStatus, name="sub_question_status"),
        nullable=False,
        default=SubQuestionStatus.PENDING,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now, onupdate=_utc_now
    )

    plan: Mapped[ResearchPlan] = relationship(back_populates="sub_questions")


class WorkflowEvent(Base):
    """Persisted, monotonically sequenced workflow event for SSE replay."""

    __tablename__ = "workflow_events"
    __table_args__ = (
        UniqueConstraint("session_id", "sequence_number", name="uq_workflow_events_session_seq"),
        CheckConstraint("sequence_number >= 1", name="sequence_number_positive"),
        Index("ix_workflow_events_session_created", "session_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    session_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("research_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    sequence_number: Mapped[int] = mapped_column(Integer, nullable=False)
    event_type: Mapped[EventType] = mapped_column(
        str_enum_type(EventType, name="workflow_event_type"),
        nullable=False,
        index=True,
    )
    event_payload: Mapped[dict[str, Any]] = mapped_column(JSONBType, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )

    session: Mapped[ResearchSession] = relationship(back_populates="events")
