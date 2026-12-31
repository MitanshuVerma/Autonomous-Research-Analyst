import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { AppProviders } from './providers';
import { createQueryClient } from './queryClient';
import { AppRouter } from './router';

function renderApp(initialPath = '/') {
  window.history.pushState({}, 'Test', initialPath);
  const client = createQueryClient();
  return render(
    <AppProviders client={client}>
      <AppRouter />
    </AppProviders>,
  );
}

describe('App shell (Phase 1)', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('renders shell header, skip link, and shows backend ok status', async () => {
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

    renderApp('/');

    expect(screen.getByRole('link', { name: 'Skip to main content' })).toBeInTheDocument();
    expect(screen.getByText('Veritas Research')).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByText(/Status: ok/i)).toBeInTheDocument();
    });
    expect(screen.getByText('API ready')).toBeInTheDocument();
  });

  it('shows unavailable backend state and banner when health check fails', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')));

    renderApp('/');

    await waitFor(() => {
      expect(screen.getByText('Backend unavailable')).toBeInTheDocument();
    });
    expect(screen.getByText('API offline')).toBeInTheDocument();
  });

  it('renders design system preview route and toggles mobile navigation', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ status: 'ok' }), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
      ),
    );

    renderApp('/design-system');

    expect(screen.getByRole('heading', { name: 'UI component primitives' })).toBeInTheDocument();

    const menuButton = screen.getByRole('button', { name: 'Open navigation menu' });
    fireEvent.click(menuButton);
    expect(screen.getByRole('navigation', { name: 'Mobile navigation' })).toBeInTheDocument();
  });

  it('renders session route shell with tabs', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ status: 'ok' }), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
      ),
    );

    renderApp('/sessions/demo-123/plan');

    expect(screen.getByRole('heading', { name: 'Research Session' })).toBeInTheDocument();
    expect(screen.getByText('demo-123')).toBeInTheDocument();
    expect(screen.getByRole('tab', { name: 'Plan review' })).toHaveAttribute(
      'aria-selected',
      'true',
    );
  });
});
