import type { ApiErrorPayload } from '@/types/api';
import { getApiBaseUrl } from './config';

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details?: unknown;
  readonly userMessage: string;

  constructor(params: {
    status: number;
    code: string;
    message: string;
    details?: unknown;
    userMessage?: string;
  }) {
    super(params.message);
    this.name = 'ApiError';
    this.status = params.status;
    this.code = params.code;
    this.details = params.details;
    this.userMessage = params.userMessage ?? toUserFriendlyMessage(params.status, params.message);
  }
}

export function toUserFriendlyMessage(status: number, fallbackMessage?: string): string {
  if (status === 0) {
    return 'Unable to reach the research backend. Check that the server is running and CORS is configured.';
  }
  if (status === 404) {
    return fallbackMessage || 'The requested research record was not found.';
  }
  if (status === 409) {
    return (
      fallbackMessage ||
      'This action conflicts with the current session state. Refresh and try again.'
    );
  }
  if (status === 422) {
    return (
      fallbackMessage || 'Please review the submitted details — the request could not be validated.'
    );
  }
  if (status === 429) {
    return 'Too many requests or a provider rate limit was reached. Wait a moment and retry.';
  }
  if (status >= 500) {
    return 'The backend encountered an unexpected error. Try again shortly.';
  }
  return fallbackMessage || 'The request failed. Please try again.';
}

export interface RequestOptions extends Omit<RequestInit, 'body'> {
  body?: unknown;
  timeoutMs?: number;
}

function buildUrl(path: string): string {
  const normalizedPath = path.startsWith('/') ? path : `/${path}`;
  return `${getApiBaseUrl()}${normalizedPath}`;
}

export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { body, timeoutMs = 15_000, headers, signal, ...rest } = options;

  const controller = new AbortController();
  const timeoutId = window.setTimeout(() => controller.abort(), timeoutMs);

  const forwardAbort = () => controller.abort();
  signal?.addEventListener('abort', forwardAbort);

  const mergedHeaders = new Headers(headers);
  if (body !== undefined && !mergedHeaders.has('Content-Type')) {
    mergedHeaders.set('Content-Type', 'application/json');
  }
  if (!mergedHeaders.has('Accept')) {
    mergedHeaders.set('Accept', 'application/json');
  }

  try {
    const response = await fetch(buildUrl(path), {
      ...rest,
      headers: mergedHeaders,
      body: body !== undefined ? JSON.stringify(body) : undefined,
      signal: controller.signal,
    });

    if (!response.ok) {
      let errorPayload: Partial<ApiErrorPayload> | undefined;
      try {
        errorPayload = (await response.json()) as Partial<ApiErrorPayload>;
      } catch {
        // Non-JSON error body; fall back to HTTP status text.
      }

      const code = errorPayload?.code ?? `HTTP_${response.status}`;
      const message =
        errorPayload?.message ??
        (response.statusText || `Request failed with status ${response.status}`);

      throw new ApiError({
        status: response.status,
        code,
        message,
        details: errorPayload?.details,
      });
    }

    if (response.status === 204) {
      return undefined as T;
    }

    return (await response.json()) as T;
  } catch (error) {
    if (error instanceof ApiError) {
      throw error;
    }
    if (error instanceof DOMException && error.name === 'AbortError') {
      throw new ApiError({
        status: 0,
        code: 'TIMEOUT_OR_ABORTED',
        message: 'Request timed out or was cancelled.',
        userMessage: 'The request timed out before the server responded. Please retry.',
      });
    }
    throw new ApiError({
      status: 0,
      code: 'NETWORK_ERROR',
      message: error instanceof Error ? error.message : 'Network error',
    });
  } finally {
    window.clearTimeout(timeoutId);
    signal?.removeEventListener('abort', forwardAbort);
  }
}
