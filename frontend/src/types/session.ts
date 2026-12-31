import type { SessionStatus } from './api';

export type SourceTypePreference = 'academic' | 'web';

export interface ResearchScopeConfig {
  date_from: string | null;
  date_to: string | null;
  source_types: SourceTypePreference[];
  max_sources: number;
  max_gap_search_rounds: number;
}

export interface CreateSessionRequest {
  research_question: string;
  scope: ResearchScopeConfig;
}

export interface ResearchSession {
  id: string;
  research_question: string;
  status: SessionStatus;
  scope_config: ResearchScopeConfig;
  current_stage: string | null;
  error_summary: string | null;
  created_at: string;
  updated_at: string;
  completed_at: string | null;
}

export const TERMINAL_SESSION_STATUSES: ReadonlySet<SessionStatus> = new Set([
  'completed',
  'failed',
  'cancelled',
]);

export function isSessionCancellable(status: SessionStatus): boolean {
  return !TERMINAL_SESSION_STATUSES.has(status);
}

export const DEFAULT_SCOPE_CONFIG: ResearchScopeConfig = {
  date_from: null,
  date_to: null,
  source_types: ['academic', 'web'],
  max_sources: 30,
  max_gap_search_rounds: 2,
};
