import type { PassageType, SourceAccessStatus } from './api';
import type { GapSearchSummary } from './gap';

export interface SourcePassage {
  id: string;
  source_id: string;
  text: string;
  passage_type: PassageType;
  page_number: number | null;
  section_title: string | null;
  paragraph_index: number | null;
  start_offset: number | null;
  end_offset: number | null;
  created_at?: string;
}

export type SourceRecordType = 'paper' | 'preprint' | 'institutional_report' | 'webpage' | 'other';

export type SearchRunStatus = 'pending' | 'running' | 'completed' | 'failed' | 'rate_limited';

export interface SearchRunRecord {
  id: string;
  sub_question_id: string | null;
  provider: string;
  query: string;
  round_number: number;
  status: SearchRunStatus;
  result_count: number | null;
  error_code: string | null;
  error_message?: string | null;
  started_at?: string | null;
  completed_at?: string | null;
}

export interface SourceRecord {
  id: string;
  session_id: string;
  title: string;
  authors: string[];
  abstract: string | null;
  publication_date: string | null;
  venue: string | null;
  doi: string | null;
  arxiv_id: string | null;
  semantic_scholar_id: string | null;
  canonical_url: string | null;
  source_type: SourceRecordType;
  access_status: SourceAccessStatus;
  providers: string[];
  sub_question_ids?: string[];
  deduplicated_count?: number | null;
  passage_count?: number | null;
  passages?: SourcePassage[];
  created_at: string;
}

export interface SourcesResponse {
  sources: SourceRecord[];
  search_runs?: SearchRunRecord[];
  gap_search_summary?: GapSearchSummary | null;
  total_count?: number | null;
}
