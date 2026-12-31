import { render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { AppProviders } from './providers';
import { createQueryClient } from './queryClient';
import { AppRouter } from './router';

function renderApp() {
  const client = createQueryClient();
  return render(
    <AppProviders client={client}>
      <AppRouter />
    </AppProviders>,
  );
}

describe('App shell (Phase 0)', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('renders brand header and shows backend ok status from health endpoint', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({ status: 'ok', service: 'veritas-backend', version: '0.1.0' }),
          {
            status: 200,
            headers: { 'Content-Type': 'application/json' },
          },
        ),
      ),
    );

    renderApp();

    expect(screen.getByText('Veritas Research')).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByText(/Status: ok/i)).toBeInTheDocument();
    });
    expect(screen.getByText(/service: veritas-backend/i)).toBeInTheDocument();
  });

  it('shows unavailable backend state gracefully when health check fails', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')));

    renderApp();

    await waitFor(() => {
      expect(screen.getByText('Backend unavailable')).toBeInTheDocument();
    });
  });
});
