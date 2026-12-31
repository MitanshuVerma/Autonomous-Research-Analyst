import type { HealthResponse } from '@/types/api';
import { apiRequest } from './client';
import { isMockApiEnabled } from './config';

export async function getHealth(signal?: AbortSignal): Promise<HealthResponse> {
  if (isMockApiEnabled()) {
    return {
      status: 'ok',
      service: 'veritas-research-mock',
      version: 'mock-phase-0',
      timestamp: new Date().toISOString(),
      mock: true,
    };
  }

  return apiRequest<HealthResponse>('/api/v1/health', {
    method: 'GET',
    signal,
    timeoutMs: 8_000,
  });
}
