import type { CreateSessionRequest, ResearchSession } from '@/types/session';
import { apiRequest } from './client';
import { isMockApiEnabled } from './config';
import { mockCancelSession, mockCreateSession, mockGetSession } from './mockStore';

export async function createSession(
  payload: CreateSessionRequest,
  signal?: AbortSignal,
): Promise<ResearchSession> {
  if (isMockApiEnabled()) {
    return mockCreateSession(payload);
  }

  return apiRequest<ResearchSession>('/api/v1/sessions', {
    method: 'POST',
    body: payload,
    signal,
  });
}

export async function getSession(
  sessionId: string,
  signal?: AbortSignal,
): Promise<ResearchSession> {
  if (isMockApiEnabled()) {
    return mockGetSession(sessionId);
  }

  return apiRequest<ResearchSession>(`/api/v1/sessions/${encodeURIComponent(sessionId)}`, {
    method: 'GET',
    signal,
  });
}

export async function cancelSession(
  sessionId: string,
  signal?: AbortSignal,
): Promise<ResearchSession> {
  if (isMockApiEnabled()) {
    return mockCancelSession(sessionId);
  }

  return apiRequest<ResearchSession>(`/api/v1/sessions/${encodeURIComponent(sessionId)}/cancel`, {
    method: 'POST',
    signal,
  });
}
