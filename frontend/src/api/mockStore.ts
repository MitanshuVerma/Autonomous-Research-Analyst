import { ApiError } from './client';
import type { CreateSessionRequest, ResearchSession } from '@/types/session';

const MOCK_SESSIONS_STORAGE_KEY = 'veritas.mock.sessions.v1';

function readMockSessions(): Record<string, ResearchSession> {
  try {
    const raw = window.localStorage.getItem(MOCK_SESSIONS_STORAGE_KEY);
    if (!raw) return {};
    return JSON.parse(raw) as Record<string, ResearchSession>;
  } catch {
    return {};
  }
}

function writeMockSessions(sessions: Record<string, ResearchSession>): void {
  try {
    window.localStorage.setItem(MOCK_SESSIONS_STORAGE_KEY, JSON.stringify(sessions));
  } catch {
    // Ignore storage quota issues in mock mode.
  }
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

  const sessions = readMockSessions();
  sessions[id] = session;
  writeMockSessions(sessions);
  return session;
}

export async function mockGetSession(sessionId: string): Promise<ResearchSession> {
  const sessions = readMockSessions();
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
  const sessions = readMockSessions();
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
  writeMockSessions(sessions);
  return updated;
}
