import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { recordRecentSession } from '@/features/research-home/recentSessions';
import { DEFAULT_SCOPE_CONFIG } from '@/types/session';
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

describe('App shell & collapsible sidebar (Phase 2)', () => {
  beforeEach(() => {
    window.localStorage.clear();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('renders collapsible sidebar, research home, and API ready status', async () => {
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
    expect(screen.getByRole('complementary', { name: 'Research sidebar' })).toBeInTheDocument();
    expect(screen.getByLabelText('Research question')).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByText('API ready')).toBeInTheDocument();
    });
  });

  it('shows bookmarked past researches in sidebar and supports collapsing to icon rail', async () => {
    recordRecentSession({
      id: 'sess-prev-1',
      research_question: 'RAG vs fine-tuning enterprise QA',
      created_at: '2026-12-30T10:00:00.000Z',
    });

    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ status: 'ok' }), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
      ),
    );

    renderApp('/');

    expect(screen.getByText('RAG vs fine-tuning enterprise QA')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Close sidebar' }));
    expect(screen.getByRole('button', { name: 'Open sidebar' })).toBeInTheDocument();
  });

  it('shows API offline badge when health check fails', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')));

    renderApp('/');

    await waitFor(() => {
      expect(screen.getByText(/API offline/i)).toBeInTheDocument();
    });
  });

  it('renders design system preview route and opens mobile sidebar drawer', async () => {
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
    fireEvent.click(screen.getByRole('button', { name: 'Open navigation menu' }));
    expect(
      screen.getByRole('complementary', { name: 'Mobile research sidebar' }),
    ).toBeInTheDocument();
  });

  it('renders session route shell with active plan tab', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockImplementation((input: string) => {
        if (input.includes('/api/v1/health')) {
          return Promise.resolve(
            new Response(JSON.stringify({ status: 'ok' }), {
              status: 200,
              headers: { 'Content-Type': 'application/json' },
            }),
          );
        }
        if (input.includes('/plan')) {
          return Promise.resolve(
            new Response(
              JSON.stringify({
                id: 'plan-demo',
                session_id: 'demo-123',
                version: 1,
                approved_at: null,
                created_at: '2026-12-31T14:00:00.000Z',
                plan_json: {
                  research_question: 'Demo question for testing?',
                  scope_assumptions: [],
                  sub_questions: [],
                },
              }),
              { status: 200, headers: { 'Content-Type': 'application/json' } },
            ),
          );
        }
        return Promise.resolve(
          new Response(
            JSON.stringify({
              id: 'demo-123',
              research_question: 'Demo question for testing?',
              status: 'awaiting_approval',
              scope_config: DEFAULT_SCOPE_CONFIG,
              current_stage: 'plan_ready',
              error_summary: null,
              created_at: '2026-12-31T14:00:00.000Z',
              updated_at: '2026-12-31T14:00:00.000Z',
              completed_at: null,
            }),
            { status: 200, headers: { 'Content-Type': 'application/json' } },
          ),
        );
      }),
    );

    renderApp('/sessions/demo-123/plan');

    expect(
      await screen.findByRole('heading', { name: 'Demo question for testing?' }),
    ).toBeInTheDocument();
    expect(screen.getByRole('tab', { name: 'Plan review' })).toHaveAttribute(
      'aria-selected',
      'true',
    );
  });
});
