import type { ResearchReportResponse } from '@/types/report';
import { apiRequest } from './client';
import { isMockApiEnabled } from './config';
import { mockGetReport } from './mockStore';

export async function getReport(
  sessionId: string,
  signal?: AbortSignal,
): Promise<ResearchReportResponse> {
  if (isMockApiEnabled()) {
    return mockGetReport(sessionId);
  }

  return apiRequest<ResearchReportResponse>(
    `/api/v1/sessions/${encodeURIComponent(sessionId)}/report`,
    {
      method: 'GET',
      signal,
    },
  );
}
