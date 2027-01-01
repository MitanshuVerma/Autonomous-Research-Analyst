import type { AggregateClaimStatus, EvidenceRelation, SourceAccessStatus } from './api';
import type { SourcePassage } from './source';

export type ClaimType =
  'finding' | 'comparison' | 'definition' | 'limitation' | 'implication' | 'other';

export interface ClaimSourceRef {
  id: string;
  title: string;
  authors?: string[];
  publication_date?: string | null;
  venue?: string | null;
  providers?: string[];
  canonical_url?: string | null;
  access_status: SourceAccessStatus;
}

export interface ClaimEvidenceItem {
  id: string;
  claim_id: string;
  passage_id: string;
  source_id: string;
  relation: EvidenceRelation;
  rationale: string;
  evidence_span: string | null;
  span_validated?: boolean;
  model_name?: string | null;
  prompt_version?: string | null;
  passage?: SourcePassage | null;
  source?: ClaimSourceRef | null;
}

export interface ClaimRecord {
  id: string;
  session_id: string;
  sub_question_id: string | null;
  sub_question_text?: string | null;
  claim_text: string;
  claim_type: ClaimType;
  aggregate_status: AggregateClaimStatus;
  verified?: boolean;
  qualifications: string[];
  limitations?: string[];
  verification_rationale: string | null;
  linked_source_count?: number;
  linked_passage_count?: number;
  source_access_statuses?: SourceAccessStatus[];
  extraction_model?: string | null;
  extraction_prompt_version?: string | null;
  created_at: string;
  updated_at?: string;
}

export interface ClaimDetailResponse extends ClaimRecord {
  evidence: ClaimEvidenceItem[];
}

export interface ClaimsResponse {
  claims: ClaimRecord[];
  total_count?: number | null;
}
