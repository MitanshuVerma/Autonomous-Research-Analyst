import type { ApprovePlanResponse, ResearchPlan, UpdatePlanRequest } from '@/types/plan';
import { apiRequest } from './client';
import { isMockApiEnabled } from './config';
import { mockApprovePlan, mockGetPlan, mockUpdatePlan } from './mockStore';

export async function getPlan(sessionId: string, signal?: AbortSignal): Promise<ResearchPlan> {
  if (isMockApiEnabled()) {
    return mockGetPlan(sessionId);
  }

  return apiRequest<ResearchPlan>(`/api/v1/sessions/${encodeURIComponent(sessionId)}/plan`, {
    method: 'GET',
    signal,
  });
}

export async function updatePlan(
  sessionId: string,
  payload: UpdatePlanRequest,
  signal?: AbortSignal,
): Promise<ResearchPlan> {
  if (isMockApiEnabled()) {
    return mockUpdatePlan(sessionId, payload);
  }

  return apiRequest<ResearchPlan>(`/api/v1/sessions/${encodeURIComponent(sessionId)}/plan`, {
    method: 'PUT',
    body: payload,
    signal,
  });
}

export async function approvePlan(
  sessionId: string,
  signal?: AbortSignal,
): Promise<ApprovePlanResponse> {
  if (isMockApiEnabled()) {
    return mockApprovePlan(sessionId);
  }

  return apiRequest<ApprovePlanResponse>(
    `/api/v1/sessions/${encodeURIComponent(sessionId)}/approve-plan`,
    {
      method: 'POST',
      signal,
    },
  );
}
