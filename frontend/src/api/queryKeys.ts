/**
 * Centralized TanStack Query key factory for cache consistency.
 */

export const queryKeys = {
  health: ['health'] as const,
  sessions: {
    all: ['sessions'] as const,
    detail: (sessionId: string) => ['sessions', sessionId] as const,
    plan: (sessionId: string) => ['sessions', sessionId, 'plan'] as const,
    sources: (sessionId: string) => ['sessions', sessionId, 'sources'] as const,
    claims: (sessionId: string) => ['sessions', sessionId, 'claims'] as const,
    report: (sessionId: string) => ['sessions', sessionId, 'report'] as const,
    followUps: (sessionId: string) => ['sessions', sessionId, 'follow-ups'] as const,
  },
  claims: {
    detail: (claimId: string) => ['claims', claimId] as const,
  },
};
