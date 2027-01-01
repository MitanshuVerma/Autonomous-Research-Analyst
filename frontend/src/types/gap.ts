export type GapStatus = 'resolved' | 'partially_resolved' | 'unresolved';

export type GapStopReason =
  | 'no_gaps_detected'
  | 'all_gaps_resolved'
  | 'no_new_evidence'
  | 'round_limit_reached'
  | 'provider_unavailable'
  | 'cancelled';

export interface EvidenceGapItem {
  id: string;
  sub_question_id: string | null;
  description: string;
  status: GapStatus;
  trigger_round: number;
  resolution_note?: string | null;
}

export interface GapSearchRound {
  round_number: number;
  triggered_by_gap_ids?: string[];
  trigger_reason?: string | null;
  queries?: string[];
  new_sources_found?: number | null;
  new_passages_found?: number | null;
  stopped_early?: boolean;
  stop_reason?: GapStopReason | null;
  note?: string | null;
}

export interface GapSearchSummary {
  ran: boolean;
  max_rounds: number;
  rounds_completed: number;
  stop_reason?: GapStopReason | null;
  stopped_early?: boolean;
  rounds: GapSearchRound[];
  gaps: EvidenceGapItem[];
}
