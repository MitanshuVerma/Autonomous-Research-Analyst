/**
 * Single configurable API base URL and explicit mock-mode switch.
 * Never store secrets or provider API keys in frontend environment variables.
 */

const DEFAULT_API_BASE_URL = 'http://localhost:8000';

export function getApiBaseUrl(): string {
  const raw = import.meta.env.VITE_API_BASE_URL?.trim();
  const base = raw && raw.length > 0 ? raw : DEFAULT_API_BASE_URL;
  return base.replace(/\/+$/, '');
}

export function isMockApiEnabled(): boolean {
  return import.meta.env.VITE_USE_MOCK_API === 'true';
}
