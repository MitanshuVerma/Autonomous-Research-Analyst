import type { EditReportResponse, ResearchReportResponse } from '@/types/report';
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

export async function editReport(
  sessionId: string,
  instruction: string,
  signal?: AbortSignal,
): Promise<EditReportResponse> {
  if (isMockApiEnabled()) {
    const current = await mockGetReport(sessionId);
    return {
      report: {
        ...current,
        version: (current.version ?? 1) + 1,
        generated_at: new Date().toISOString(),
      },
      edit_summary: `Mock mode: simulated edit for "${instruction.trim()}".`,
    };
  }

  return apiRequest<EditReportResponse>(
    `/api/v1/sessions/${encodeURIComponent(sessionId)}/report/edit`,
    {
      method: 'POST',
      body: { instruction },
      signal,
    },
  );
}
