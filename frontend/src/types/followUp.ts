import type { AggregateClaimStatus, EvidenceRelation } from './api';

export interface FollowUpCitation {
  /** Stable backend claim ID. Clicking opens EvidenceInspectorDrawer directly. */
  claim_id: string;
  label?: string | null;
  claim_status?: AggregateClaimStatus | null;
  relation?: EvidenceRelation | null;
  source_title?: string | null;
}

export interface AskFollowUpRequest {
  question: string;
}

export interface AskFollowUpResponse {
  id: string;
  session_id: string;
  question: string;
  answer_blocks: string[];
  citations: FollowUpCitation[];
  insufficient_evidence: boolean;
  has_contradictory_evidence?: boolean;
  /** True ONLY if a bounded new search ran to answer this follow-up. */
  used_new_search?: boolean;
  created_at: string;
}

export interface FollowUpMessage {
  id: string;
  role: 'user' | 'assistant';
  text: string;
  blocks?: string[];
  citations?: FollowUpCitation[];
  insufficient_evidence?: boolean;
  has_contradictory_evidence?: boolean;
  used_new_search?: boolean;
  created_at: string;
}

export interface ExportMarkdownResult {
  filename: string;
  markdown: string;
}
