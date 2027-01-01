import type { AggregateClaimStatus, SourceAccessStatus } from './api';

export type ReportSectionKind =
  | 'executive_summary'
  | 'scope_method'
  | 'findings'
  | 'agreements_disagreements'
  | 'gaps_limitations'
  | 'conclusion';

export interface ReportBlock {
  id: string;
  block_type: 'paragraph' | 'claim';
  text: string;
  /** Stable backend claim ID. Only present for factual claim blocks. */
  claim_id?: string | null;
  claim_status?: AggregateClaimStatus | null;
  source_ids?: string[];
  sub_question_id?: string | null;
}

export interface ReportSection {
  id: string;
  kind: ReportSectionKind;
  title: string;
  blocks: ReportBlock[];
}

export interface ReportReference {
  source_id: string;
  citation_key?: string | null;
  title: string;
  authors?: string[];
  publication_date?: string | null;
  venue?: string | null;
  canonical_url?: string | null;
  access_status: SourceAccessStatus;
  providers?: string[];
}

export interface ResearchReportResponse {
  id: string;
  session_id: string;
  title: string;
  research_question: string;
  version?: number;
  generated_at: string;
  sections: ReportSection[];
  references: ReportReference[];
  /** Raw Markdown fallback preserved when structured blocks are absent or incomplete. */
  markdown_fallback?: string | null;
  model_name?: string | null;
  prompt_version?: string | null;
}

export interface EditReportRequest {
  instruction: string;
}

export interface EditReportResponse {
  report: ResearchReportResponse;
  edit_summary: string;
}
