import type { SourceTypePreference } from './session';

export const MIN_SUB_QUESTIONS = 3;
export const MAX_SUB_QUESTIONS = 8;

export interface PlanSubQuestion {
  id: string;
  question: string;
  search_queries: string[];
  source_types: SourceTypePreference[];
  inclusion_criteria: string[];
  exclusion_criteria: string[];
  display_order: number;
}

export interface ResearchPlanPayload {
  research_question: string;
  scope_assumptions: string[];
  sub_questions: PlanSubQuestion[];
  date_from?: string | null;
  date_to?: string | null;
}

export interface ResearchPlan {
  id: string;
  session_id: string;
  version: number;
  plan_json: ResearchPlanPayload;
  approved_at: string | null;
  created_at: string;
  updated_at?: string;
}

export interface UpdatePlanRequest {
  plan_json: ResearchPlanPayload;
}

export interface ApprovePlanResponse {
  plan: ResearchPlan;
  session_status?: string;
}
