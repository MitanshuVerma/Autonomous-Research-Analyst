import type {
  AskFollowUpRequest,
  AskFollowUpResponse,
  ExportMarkdownResult,
} from '@/types/followUp';
import { ApiError, apiRequest } from './client';
import { getApiBaseUrl, isMockApiEnabled } from './config';
import { mockAskFollowUp, mockExportReportMarkdown } from './mockStore';

export async function askFollowUp(
  sessionId: string,
  payload: AskFollowUpRequest,
  signal?: AbortSignal,
): Promise<AskFollowUpResponse> {
  if (isMockApiEnabled()) {
    return mockAskFollowUp(sessionId, payload);
  }

  return apiRequest<AskFollowUpResponse>(
    `/api/v1/sessions/${encodeURIComponent(sessionId)}/follow-ups`,
    {
      method: 'POST',
      body: payload,
      signal,
    },
  );
}

function parseFilenameFromHeader(header: string | null, sessionId: string): string {
  if (header) {
    const match = header.match(/filename\*?=(?:UTF-8''|")?([^";\n]+)"?/i);
    if (match?.[1]) {
      return decodeURIComponent(match[1].trim());
    }
  }
  const safeId = sessionId.replace(/[^a-zA-Z0-9_-]/g, '_');
  return `veritas-report-${safeId}.md`;
}

export async function exportReportMarkdown(
  sessionId: string,
  signal?: AbortSignal,
): Promise<ExportMarkdownResult> {
  if (isMockApiEnabled()) {
    return mockExportReportMarkdown(sessionId);
  }

  const url = `${getApiBaseUrl()}/api/v1/sessions/${encodeURIComponent(sessionId)}/export.md`;

  let response: Response;
  try {
    response = await fetch(url, {
      method: 'GET',
      headers: { Accept: 'text/markdown, text/plain;q=0.9' },
      signal,
    });
  } catch (err) {
    throw new ApiError({
      status: 0,
      code: 'NETWORK_ERROR',
      message: err instanceof Error ? err.message : 'Network error',
    });
  }

  if (!response.ok) {
    let message = '';
    let code = 'EXPORT_FAILED';
    try {
      const json = (await response.json()) as { message?: string; code?: string };
      message = json.message ?? '';
      code = json.code ?? code;
    } catch {
      message = await response.text().catch(() => '');
    }

    throw new ApiError({
      status: response.status,
      code,
      message: message || `Export failed with status ${response.status}`,
      userMessage:
        response.status === 404
          ? 'No report is available to export yet for this session.'
          : undefined,
    });
  }

  const markdown = await response.text();
  const filename = parseFilenameFromHeader(response.headers.get('Content-Disposition'), sessionId);

  return { filename, markdown };
}

export interface ExportPdfResult {
  filename: string;
  blob: Blob;
}

export async function exportReportPdf(
  sessionId: string,
  signal?: AbortSignal,
): Promise<ExportPdfResult> {
  const url = `${getApiBaseUrl()}/api/v1/sessions/${encodeURIComponent(sessionId)}/export.pdf`;

  let response: Response;
  try {
    response = await fetch(url, {
      method: 'GET',
      headers: { Accept: 'application/pdf' },
      signal,
    });
  } catch (err) {
    throw new ApiError({
      status: 0,
      code: 'NETWORK_ERROR',
      message: err instanceof Error ? err.message : 'Network error',
    });
  }

  if (!response.ok) {
    let message = '';
    let code = 'EXPORT_FAILED';
    try {
      const json = (await response.json()) as { message?: string; code?: string };
      message = json.message ?? '';
      code = json.code ?? code;
    } catch {
      message = await response.text().catch(() => '');
    }

    throw new ApiError({
      status: response.status,
      code,
      message: message || `PDF export failed with status ${response.status}`,
      userMessage:
        response.status === 404
          ? 'No report is available to export as PDF yet for this session.'
          : undefined,
    });
  }

  const blob = await response.blob();
  const rawFilename = parseFilenameFromHeader(
    response.headers.get('Content-Disposition'),
    sessionId,
  );
  const filename = rawFilename.endsWith('.pdf')
    ? rawFilename
    : `veritas-report-${sessionId.replace(/[^a-zA-Z0-9_-]/g, '_')}.pdf`;

  return { filename, blob };
}
