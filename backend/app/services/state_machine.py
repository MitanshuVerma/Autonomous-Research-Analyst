"""Central session state machine and workflow initiation/cancellation guards."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

from app.core.enums import (
    ACTIVE_WORKFLOW_STATUSES,
    CANCELLABLE_SESSION_STATUSES,
    TERMINAL_SESSION_STATUSES,
    SessionStatus,
)
from app.core.errors import ConflictError
from app.db.models.session import ResearchSession

ALLOWED_SESSION_TRANSITIONS: dict[SessionStatus, frozenset[SessionStatus]] = {
    SessionStatus.DRAFT: frozenset(
        {
            SessionStatus.PLANNING,
            SessionStatus.FAILED,
            SessionStatus.CANCELLED,
        }
    ),
    SessionStatus.PLANNING: frozenset(
        {
            SessionStatus.AWAITING_APPROVAL,
            SessionStatus.FAILED,
            SessionStatus.CANCELLED,
        }
    ),
    SessionStatus.AWAITING_APPROVAL: frozenset(
        {
            SessionStatus.PLANNING,
            SessionStatus.SEARCHING,
            SessionStatus.FAILED,
            SessionStatus.CANCELLED,
        }
    ),
    SessionStatus.SEARCHING: frozenset(
        {
            SessionStatus.EXTRACTING,
            SessionStatus.FAILED,
            SessionStatus.CANCELLED,
        }
    ),
    SessionStatus.EXTRACTING: frozenset(
        {
            SessionStatus.VERIFYING,
            SessionStatus.FAILED,
            SessionStatus.CANCELLED,
        }
    ),
    SessionStatus.VERIFYING: frozenset(
        {
            SessionStatus.GAP_SEARCHING,
            SessionStatus.GENERATING_REPORT,
            SessionStatus.FAILED,
            SessionStatus.CANCELLED,
        }
    ),
    SessionStatus.GAP_SEARCHING: frozenset(
        {
            SessionStatus.EXTRACTING,
            SessionStatus.VERIFYING,
            SessionStatus.GENERATING_REPORT,
            SessionStatus.FAILED,
            SessionStatus.CANCELLED,
        }
    ),
    SessionStatus.GENERATING_REPORT: frozenset(
        {
            SessionStatus.COMPLETED,
            SessionStatus.FAILED,
            SessionStatus.CANCELLED,
        }
    ),
    SessionStatus.COMPLETED: frozenset(),
    SessionStatus.FAILED: frozenset(),
    SessionStatus.CANCELLED: frozenset(),
}


def is_transition_allowed(current: SessionStatus, target: SessionStatus) -> bool:
    """Return True if transitioning from current to target is legal."""
    return target in ALLOWED_SESSION_TRANSITIONS.get(current, frozenset())


def assert_transition_allowed(current: SessionStatus, target: SessionStatus) -> None:
    """Raise ConflictError when a session transition is not permitted."""
    if not is_transition_allowed(current, target):
        raise ConflictError(
            message=f"Cannot transition session from '{current.value}' to '{target.value}'.",
            code="invalid_state_transition",
        )


def transition_session_status(
    session: ResearchSession,
    target: SessionStatus,
    *,
    current_stage: str | None = None,
    error_summary: str | None = None,
) -> ResearchSession:
    """Validate and apply a status transition on a ResearchSession ORM instance."""
    assert_transition_allowed(session.status, target)
    now = datetime.now(UTC)

    session.status = target
    session.current_stage = current_stage if current_stage is not None else target.value
    session.updated_at = now

    if error_summary is not None:
        session.error_summary = error_summary

    if target in TERMINAL_SESSION_STATUSES:
        session.completed_at = now
        session.active_run_id = None

    return session


def claim_workflow_run(session: ResearchSession, *, run_id: UUID | None = None) -> UUID:
    """Guard against duplicate workflow starts and transition approved session to searching."""
    if session.active_run_id is not None or session.status in ACTIVE_WORKFLOW_STATUSES:
        raise ConflictError(
            message="A research workflow run is already active for this session.",
            code="workflow_already_started",
        )
    if session.status != SessionStatus.AWAITING_APPROVAL:
        raise ConflictError(
            message="The research plan must be approved before searching.",
            code="plan_not_approved",
        )

    assigned_run_id = run_id or uuid4()
    session.active_run_id = assigned_run_id
    transition_session_status(session, SessionStatus.SEARCHING, current_stage="searching")
    return assigned_run_id


def request_session_cancellation(session: ResearchSession) -> ResearchSession:
    """Request cancellation on a non-terminal session and reject terminal sessions."""
    if session.status not in CANCELLABLE_SESSION_STATUSES:
        raise ConflictError(
            message=f"Session in status '{session.status.value}' cannot be cancelled.",
            code="session_not_cancellable",
        )

    now = datetime.now(UTC)
    session.cancel_requested_at = now

    # Active background runners cooperatively check cancel_requested_at;
    # when no worker is running yet, finalize cancellation immediately.
    if session.active_run_id is None:
        transition_session_status(session, SessionStatus.CANCELLED, current_stage="cancelled")
    else:
        session.updated_at = now

    return session
