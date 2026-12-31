"""Centralized domain enums matching the shared frontend/backend wire contract.

All enum values are lowercase snake_case strings to match `docs/api-contract.md`
and `frontend/src/types/api.ts` verbatim.
"""

from enum import StrEnum


class SessionStatus(StrEnum):
    DRAFT = "draft"
    PLANNING = "planning"
    AWAITING_APPROVAL = "awaiting_approval"
    SEARCHING = "searching"
    EXTRACTING = "extracting"
    VERIFYING = "verifying"
    GAP_SEARCHING = "gap_searching"
    GENERATING_REPORT = "generating_report"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class EvidenceRelation(StrEnum):
    SUPPORTS = "supports"
    CONTRADICTS = "contradicts"
    MENTIONS_ONLY = "mentions_only"
    UNRELATED = "unrelated"
    UNCLEAR = "unclear"


class AggregateClaimStatus(StrEnum):
    SUPPORTED = "supported"
    CONTRADICTED = "contradicted"
    UNSUPPORTED = "unsupported"
    DISPUTED = "disputed"
    NEEDS_REVIEW = "needs_review"


class SourceAccessStatus(StrEnum):
    METADATA_ONLY = "metadata_only"
    ABSTRACT_ONLY = "abstract_only"
    FULL_TEXT_ACCESSIBLE = "full_text_accessible"
    INACCESSIBLE = "inaccessible"


class PassageType(StrEnum):
    FULL_TEXT = "full_text"
    ABSTRACT = "abstract"
    SNIPPET = "snippet"


class EventType(StrEnum):
    SESSION_CREATED = "session.created"
    PLAN_GENERATED = "plan.generated"
    PLAN_APPROVED = "plan.approved"
    SEARCH_STARTED = "search.started"
    SEARCH_COMPLETED = "search.completed"
    SOURCE_ADDED = "source.added"
    PASSAGE_EXTRACTED = "passage.extracted"
    CLAIM_EXTRACTED = "claim.extracted"
    CLAIM_VERIFIED = "claim.verified"
    GAP_SEARCH_STARTED = "gap_search.started"
    GAP_SEARCH_COMPLETED = "gap_search.completed"
    REPORT_GENERATED = "report.generated"
    SESSION_COMPLETED = "session.completed"
    SESSION_FAILED = "session.failed"


class SubQuestionStatus(StrEnum):
    PENDING = "pending"
    SEARCHING = "searching"
    COMPLETED = "completed"
    FAILED = "failed"


class SearchRunStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    RATE_LIMITED = "rate_limited"


class SourceType(StrEnum):
    PAPER = "paper"
    PREPRINT = "preprint"
    INSTITUTIONAL_REPORT = "institutional_report"
    WEBPAGE = "webpage"
    OTHER = "other"


class ClaimType(StrEnum):
    FINDING = "finding"
    COMPARISON = "comparison"
    DEFINITION = "definition"
    LIMITATION = "limitation"
    IMPLICATION = "implication"
    OTHER = "other"


class MessageRole(StrEnum):
    USER = "user"
    ASSISTANT = "assistant"


TERMINAL_SESSION_STATUSES: frozenset[SessionStatus] = frozenset(
    {
        SessionStatus.COMPLETED,
        SessionStatus.FAILED,
        SessionStatus.CANCELLED,
    }
)

ACTIVE_WORKFLOW_STATUSES: frozenset[SessionStatus] = frozenset(
    {
        SessionStatus.SEARCHING,
        SessionStatus.EXTRACTING,
        SessionStatus.VERIFYING,
        SessionStatus.GAP_SEARCHING,
        SessionStatus.GENERATING_REPORT,
    }
)

CANCELLABLE_SESSION_STATUSES: frozenset[SessionStatus] = frozenset(
    status for status in SessionStatus if status not in TERMINAL_SESSION_STATUSES
)

MAX_GAP_SEARCH_ROUNDS = 2
