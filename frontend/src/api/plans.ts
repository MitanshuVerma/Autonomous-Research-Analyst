import type {
  ApprovePlanResponse,
  PlanSubQuestion,
  ResearchPlan,
  UpdatePlanRequest,
} from '@/types/plan';
import { apiRequest } from './client';
import { isMockApiEnabled } from './config';
import { mockApprovePlan, mockGetPlan, mockUpdatePlan } from './mockStore';

interface BackendFlatPlan {
  id: string;
  session_id: string;
  version: number;
  research_question: string;
  scope_assumptions?: string[];
  ambiguities?: string[];
  comparison_dimensions?: string[];
  sub_questions?: PlanSubQuestion[];
  approved_at: string | null;
  created_at: string;
  updated_at?: string;
}

/**
 * Normalizes either the backend's flat `ResearchPlanResponse` or the wrapped
 * `{ plan_json: ... }` shape used in older fixtures into `ResearchPlan`.
 */
function normalizePlanResponse(raw: ResearchPlan | BackendFlatPlan): ResearchPlan {
  if ('plan_json' in raw && raw.plan_json) {
    return raw;
  }

  const flat = raw as BackendFlatPlan;
  return {
    id: flat.id,
    session_id: flat.session_id,
    version: flat.version,
    approved_at: flat.approved_at,
    created_at: flat.created_at,
    updated_at: flat.updated_at,
    plan_json: {
      research_question: flat.research_question ?? '',
      scope_assumptions: flat.scope_assumptions ?? [],
      sub_questions: (flat.sub_questions ?? []).map((sq, index) => ({
        ...sq,
        source_types:
          Array.isArray(sq.source_types) && sq.source_types.length > 0
            ? sq.source_types
            : ['academic', 'web'],
        inclusion_criteria: Array.isArray(sq.inclusion_criteria) ? sq.inclusion_criteria : [],
        exclusion_criteria: Array.isArray(sq.exclusion_criteria) ? sq.exclusion_criteria : [],
        display_order: typeof sq.display_order === 'number' ? sq.display_order : index,
      })),
    },
  };
}

function toBackendUpdateBody(payload: UpdatePlanRequest) {
  return {
    scope_assumptions: payload.plan_json.scope_assumptions,
    ambiguities: [],
    comparison_dimensions: [],
    sub_questions: payload.plan_json.sub_questions.map((sq) => ({
      question: sq.question,
      search_queries: sq.search_queries,
      source_types:
        Array.isArray(sq.source_types) && sq.source_types.length > 0
          ? sq.source_types
          : ['academic', 'web'],
      inclusion_criteria: sq.inclusion_criteria ?? [],
      exclusion_criteria: sq.exclusion_criteria ?? [],
    })),
  };
}

export async function getPlan(sessionId: string, signal?: AbortSignal): Promise<ResearchPlan> {
  if (isMockApiEnabled()) {
    return mockGetPlan(sessionId);
  }

  const raw = await apiRequest<ResearchPlan | BackendFlatPlan>(
    `/api/v1/sessions/${encodeURIComponent(sessionId)}/plan`,
    {
      method: 'GET',
      signal,
    },
  );
  return normalizePlanResponse(raw);
}

export async function updatePlan(
  sessionId: string,
  payload: UpdatePlanRequest,
  signal?: AbortSignal,
): Promise<ResearchPlan> {
  if (isMockApiEnabled()) {
    return mockUpdatePlan(sessionId, payload);
  }

  const raw = await apiRequest<ResearchPlan | BackendFlatPlan>(
    `/api/v1/sessions/${encodeURIComponent(sessionId)}/plan`,
    {
      method: 'PUT',
      body: toBackendUpdateBody(payload),
      signal,
    },
  );
  return normalizePlanResponse(raw);
}

export async function approvePlan(
  sessionId: string,
  signal?: AbortSignal,
): Promise<ApprovePlanResponse> {
  if (isMockApiEnabled()) {
    return mockApprovePlan(sessionId);
  }

  const raw = await apiRequest<{
    plan: ResearchPlan | BackendFlatPlan;
    session?: { status?: string };
    session_status?: string;
  }>(`/api/v1/sessions/${encodeURIComponent(sessionId)}/approve-plan`, {
    method: 'POST',
    signal,
  });

  return {
    plan: normalizePlanResponse(raw.plan),
    session_status: raw.session_status ?? raw.session?.status,
  };
}
