import type { SourcesResponse } from '@/types/source';
import { apiRequest } from './client';
import { isMockApiEnabled } from './config';
import { mockGetSources } from './mockStore';

export async function getSources(
  sessionId: string,
  signal?: AbortSignal,
): Promise<SourcesResponse> {
  if (isMockApiEnabled()) {
    return mockGetSources(sessionId);
  }

  return apiRequest<SourcesResponse>(`/api/v1/sessions/${encodeURIComponent(sessionId)}/sources`, {
    method: 'GET',
    signal,
  });
}
