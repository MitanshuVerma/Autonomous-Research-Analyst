import type { SourcePassage, SourcesResponse } from '@/types/source';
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

export async function getSourcePassages(
  sessionId: string,
  sourceId: string,
  signal?: AbortSignal,
): Promise<SourcePassage[]> {
  if (isMockApiEnabled()) {
    const res = await mockGetSources(sessionId);
    return res.sources.find((s) => s.id === sourceId)?.passages ?? [];
  }

  return apiRequest<SourcePassage[]>(
    `/api/v1/sessions/${encodeURIComponent(sessionId)}/sources/${encodeURIComponent(sourceId)}/passages`,
    {
      method: 'GET',
      signal,
    },
  );
}
