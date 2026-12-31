/**
 * Exact backend enum values and shared API contracts.
 * Source of truth: mitanshuimplementation.md & prd_4.md.
 * Will be generated/synced from contracts/openapi.json once committed.
 */

export const SESSION_STATUSES = [
  'draft',
  'planning',
  'awaiting_approval',
  'searching',
  'extracting',
  'verifying',
  'gap_searching',
  'generating_report',
  'completed',
  'failed',
  'cancelled',
] as const;

export type SessionStatus = (typeof SESSION_STATUSES)[number];

export const EVIDENCE_RELATIONS = [
  'supports',
  'contradicts',
  'mentions_only',
  'unrelated',
  'unclear',
] as const;

export type EvidenceRelation = (typeof EVIDENCE_RELATIONS)[number];

export const AGGREGATE_CLAIM_STATUSES = [
  'supported',
  'contradicted',
  'unsupported',
  'disputed',
  'needs_review',
] as const;

export type AggregateClaimStatus = (typeof AGGREGATE_CLAIM_STATUSES)[number];

export const SOURCE_ACCESS_STATUSES = [
  'metadata_only',
  'abstract_only',
  'full_text_accessible',
  'inaccessible',
] as const;

export type SourceAccessStatus = (typeof SOURCE_ACCESS_STATUSES)[number];

export const PASSAGE_TYPES = ['full_text', 'abstract', 'snippet'] as const;

export type PassageType = (typeof PASSAGE_TYPES)[number];

export const SSE_EVENT_TYPES = [
  'session.created',
  'plan.generated',
  'plan.approved',
  'search.started',
  'search.completed',
  'source.added',
  'passage.extracted',
  'claim.extracted',
  'claim.verified',
  'gap_search.started',
  'gap_search.completed',
  'report.generated',
  'session.completed',
  'session.failed',
] as const;

export type SseEventType = (typeof SSE_EVENT_TYPES)[number];

export interface ApiErrorPayload {
  code: string;
  message: string;
  details?: unknown;
}

export interface HealthResponse {
  status: 'ok' | 'degraded' | 'error';
  service?: string;
  version?: string;
  timestamp?: string;
  mock?: boolean;
}
