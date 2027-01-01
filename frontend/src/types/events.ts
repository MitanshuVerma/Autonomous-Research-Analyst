import type { SseEventType } from './api';

export interface SessionEventCounts {
  sources?: number | null;
  passages?: number | null;
  claims?: number | null;
  verified_claims?: number | null;
}

export interface SessionEventRecord {
  id: string;
  sequence: number | null;
  event_type: SseEventType;
  timestamp: string;
  message?: string | null;
  sub_question_id?: string | null;
  provider?: string | null;
  counts?: SessionEventCounts | null;
  error_code?: string | null;
  error_message?: string | null;
  partial_failure?: boolean;
  payload?: Record<string, unknown>;
}

export type ProgressStreamState =
  'idle' | 'connecting' | 'live' | 'reconnecting' | 'closed' | 'error';
