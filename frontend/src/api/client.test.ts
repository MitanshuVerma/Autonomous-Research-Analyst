import { afterEach, describe, expect, it, vi } from 'vitest';
import { ApiError, apiRequest, toUserFriendlyMessage } from './client';
import { getApiBaseUrl } from './config';

describe('API client', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('returns the configured default base URL without trailing slash', () => {
    expect(getApiBaseUrl()).toBe('http://localhost:8000');
  });

  it('maps HTTP status codes to clear user messages', () => {
    expect(toUserFriendlyMessage(404)).toMatch(/not found/i);
    expect(toUserFriendlyMessage(409)).toMatch(/conflicts/i);
    expect(toUserFriendlyMessage(422)).toMatch(/validated/i);
    expect(toUserFriendlyMessage(429)).toMatch(/rate limit/i);
  });

  it('parses JSON response on success', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ status: 'ok', service: 'veritas-api' }), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
      ),
    );

    const data = await apiRequest<{ status: string; service: string }>('/api/v1/health');
    expect(data).toEqual({ status: 'ok', service: 'veritas-api' });
  });

  it('throws structured ApiError for backend error responses', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ code: 'SESSION_NOT_FOUND', message: 'Missing session' }), {
          status: 404,
          headers: { 'Content-Type': 'application/json' },
        }),
      ),
    );

    await expect(apiRequest('/api/v1/sessions/unknown')).rejects.toMatchObject({
      name: 'ApiError',
      status: 404,
      code: 'SESSION_NOT_FOUND',
      message: 'Missing session',
    } satisfies Partial<ApiError>);
  });
});
