import type { ApprovePlanResponse, ResearchPlan, UpdatePlanRequest } from '@/types/plan';
import type { CreateSessionRequest, ResearchSession } from '@/types/session';
import { ApiError } from './client';

const MOCK_SESSIONS_STORAGE_KEY = 'veritas.mock.sessions.v1';
const MOCK_PLANS_STORAGE_KEY = 'veritas.mock.plans.v1';

function readRecord<T>(key: string): Record<string, T> {
  try {
    const raw = window.localStorage.getItem(key);
    if (!raw) return {};
    return JSON.parse(raw) as Record<string, T>;
  } catch {
    return {};
  }
}

function writeRecord<T>(key: string, value: Record<string, T>): void {
  try {
    window.localStorage.setItem(key, JSON.stringify(value));
  } catch {
    // Ignore storage quota issues in mock mode.
  }
}

function buildDefaultMockPlan(session: ResearchSession): ResearchPlan {
  const now = new Date().toISOString();
  return {
    id: `plan-${session.id}`,
    session_id: session.id,
    version: 1,
    approved_at: null,
    created_at: now,
    updated_at: now,
    plan_json: {
      research_question: session.research_question,
      scope_assumptions: [
        'Focus on empirical evaluations and technical comparisons where available.',
        'Clearly distinguish peer-reviewed papers from preprints and web sources.',
      ],
      date_from: session.scope_config.date_from,
      date_to: session.scope_config.date_to,
      sub_questions: [
        {
          id: 'sq_01',
          question:
            'What types of knowledge update frequency and freshness requirements favor RAG over fine-tuning?',
          search_queries: [
            'RAG vs fine-tuning dynamic knowledge update evaluation',
            'retrieval augmented generation enterprise QA freshness',
          ],
          source_types: session.scope_config.source_types,
          inclusion_criteria: ['Empirical benchmark or technical architecture evaluation'],
          exclusion_criteria: ['Purely promotional vendor blogs without methodology'],
          display_order: 0,
        },
        {
          id: 'sq_02',
          question:
            'How do hallucination rates, citation traceability, and grounding compare between RAG and fine-tuning?',
          search_queries: [
            'RAG hallucination reduction groundedness comparison fine-tuning',
            'source attribution enterprise LLM QA evaluation',
          ],
          source_types: session.scope_config.source_types,
          inclusion_criteria: ['Reports measurable grounding or factuality metrics'],
          exclusion_criteria: ['Unrelated creative writing tasks'],
          display_order: 1,
        },
        {
          id: 'sq_03',
          question:
            'What latency, infrastructure, and total cost trade-offs distinguish RAG from fine-tuning in production?',
          search_queries: [
            'RAG vs fine-tuning inference cost latency enterprise',
            'LLM adaptation deployment trade-offs empirical study',
          ],
          source_types: session.scope_config.source_types,
          inclusion_criteria: ['Includes operational, training, or serving cost discussion'],
          exclusion_criteria: ['Outdated pre-transformer approaches'],
          display_order: 2,
        },
      ],
    },
  };
}

export async function mockCreateSession(payload: CreateSessionRequest): Promise<ResearchSession> {
  const now = new Date().toISOString();
  const id =
    typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function'
      ? crypto.randomUUID()
      : `mock-${Date.now()}`;

  const session: ResearchSession = {
    id,
    research_question: payload.research_question,
    status: 'awaiting_approval',
    scope_config: payload.scope,
    current_stage: 'plan_ready_mock',
    error_summary: null,
    created_at: now,
    updated_at: now,
    completed_at: null,
  };

  const sessions = readRecord<ResearchSession>(MOCK_SESSIONS_STORAGE_KEY);
  sessions[id] = session;
  writeRecord(MOCK_SESSIONS_STORAGE_KEY, sessions);

  const plans = readRecord<ResearchPlan>(MOCK_PLANS_STORAGE_KEY);
  plans[id] = buildDefaultMockPlan(session);
  writeRecord(MOCK_PLANS_STORAGE_KEY, plans);

  return session;
}

export async function mockGetSession(sessionId: string): Promise<ResearchSession> {
  const sessions = readRecord<ResearchSession>(MOCK_SESSIONS_STORAGE_KEY);
  const existing = sessions[sessionId];
  if (!existing) {
    throw new ApiError({
      status: 404,
      code: 'SESSION_NOT_FOUND',
      message: `Mock session "${sessionId}" was not found.`,
      userMessage: 'No research session was found for this ID.',
    });
  }
  return existing;
}

export async function mockCancelSession(sessionId: string): Promise<ResearchSession> {
  const sessions = readRecord<ResearchSession>(MOCK_SESSIONS_STORAGE_KEY);
  const existing = sessions[sessionId];
  if (!existing) {
    throw new ApiError({
      status: 404,
      code: 'SESSION_NOT_FOUND',
      message: `Mock session "${sessionId}" was not found.`,
      userMessage: 'No research session was found for this ID.',
    });
  }
  if (
    existing.status === 'completed' ||
    existing.status === 'failed' ||
    existing.status === 'cancelled'
  ) {
    throw new ApiError({
      status: 409,
      code: 'SESSION_NOT_CANCELLABLE',
      message: `Cannot cancel session in "${existing.status}" state.`,
    });
  }
  const updated: ResearchSession = {
    ...existing,
    status: 'cancelled',
    current_stage: 'cancelled',
    updated_at: new Date().toISOString(),
  };
  sessions[sessionId] = updated;
  writeRecord(MOCK_SESSIONS_STORAGE_KEY, sessions);
  return updated;
}

export async function mockGetPlan(sessionId: string): Promise<ResearchPlan> {
  const plans = readRecord<ResearchPlan>(MOCK_PLANS_STORAGE_KEY);
  const existing = plans[sessionId];
  if (existing) return existing;

  const session = await mockGetSession(sessionId);
  const created = buildDefaultMockPlan(session);
  plans[sessionId] = created;
  writeRecord(MOCK_PLANS_STORAGE_KEY, plans);
  return created;
}

export async function mockUpdatePlan(
  sessionId: string,
  payload: UpdatePlanRequest,
): Promise<ResearchPlan> {
  const existing = await mockGetPlan(sessionId);
  if (existing.approved_at) {
    throw new ApiError({
      status: 409,
      code: 'PLAN_ALREADY_APPROVED',
      message: 'Approved plans cannot be edited.',
    });
  }
  const updated: ResearchPlan = {
    ...existing,
    version: existing.version + 1,
    plan_json: payload.plan_json,
    updated_at: new Date().toISOString(),
  };
  const plans = readRecord<ResearchPlan>(MOCK_PLANS_STORAGE_KEY);
  plans[sessionId] = updated;
  writeRecord(MOCK_PLANS_STORAGE_KEY, plans);
  return updated;
}

export async function mockApprovePlan(sessionId: string): Promise<ApprovePlanResponse> {
  const existing = await mockGetPlan(sessionId);
  if (existing.approved_at) {
    return { plan: existing, session_status: 'searching' };
  }
  const now = new Date().toISOString();
  const approvedPlan: ResearchPlan = {
    ...existing,
    approved_at: now,
    updated_at: now,
  };
  const plans = readRecord<ResearchPlan>(MOCK_PLANS_STORAGE_KEY);
  plans[sessionId] = approvedPlan;
  writeRecord(MOCK_PLANS_STORAGE_KEY, plans);

  const sessions = readRecord<ResearchSession>(MOCK_SESSIONS_STORAGE_KEY);
  const session = sessions[sessionId];
  if (session) {
    sessions[sessionId] = {
      ...session,
      status: 'searching',
      current_stage: 'searching_mock',
      updated_at: now,
    };
    writeRecord(MOCK_SESSIONS_STORAGE_KEY, sessions);
  }

  return { plan: approvedPlan, session_status: 'searching' };
}
