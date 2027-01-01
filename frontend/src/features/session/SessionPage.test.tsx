import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { AppProviders } from '@/app/providers';
import { createQueryClient } from '@/app/queryClient';
import { DEFAULT_SCOPE_CONFIG, type ResearchSession } from '@/types/session';
import { SessionPage } from './SessionPage';

function renderSession(sessionId: string) {
  const client = createQueryClient();
  return render(
    <AppProviders client={client}>
      <MemoryRouter initialEntries={[`/sessions/${sessionId}`]}>
        <Routes>
          <Route path="/sessions/:sessionId" element={<SessionPage activeTab="overview" />} />
        </Routes>
      </MemoryRouter>
    </AppProviders>,
  );
}

const baseSession: ResearchSession = {
  id: 'sess-abc',
  research_question: 'When is RAG preferable to fine-tuning?',
  status: 'awaiting_approval',
  scope_config: DEFAULT_SCOPE_CONFIG,
  current_stage: 'plan_ready',
  error_summary: null,
  created_at: '2026-12-31T14:00:00.000Z',
  updated_at: '2026-12-31T14:05:00.000Z',
  completed_at: null,
};

describe('SessionPage (Phase 2)', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('loads session details and allows cancellation with confirmation when cancellable', async () => {
    const cancelledSession: ResearchSession = {
      ...baseSession,
      status: 'cancelled',
      current_stage: 'cancelled',
    };

    const fetchSpy = vi
      .fn()
      .mockResolvedValueOnce(
        new Response(JSON.stringify(baseSession), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify(cancelledSession), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
      );
    vi.stubGlobal('fetch', fetchSpy);

    renderSession('sess-abc');

    expect(
      await screen.findByRole('heading', { name: 'When is RAG preferable to fine-tuning?' }),
    ).toBeInTheDocument();
    expect(screen.getByText('Awaiting approval')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Cancel session' }));
    fireEvent.click(screen.getByRole('button', { name: 'Confirm cancellation' }));

    await waitFor(() => {
      expect(screen.getAllByText('Cancelled').length).toBeGreaterThanOrEqual(1);
    });
    expect(screen.queryByRole('button', { name: 'Cancel session' })).not.toBeInTheDocument();
  });

  it('hides cancel button and renders error summary for failed sessions', async () => {
    const failedSession: ResearchSession = {
      ...baseSession,
      status: 'failed',
      error_summary: 'All configured search providers timed out.',
    };
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify(failedSession), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
      ),
    );

    renderSession('sess-abc');

    expect((await screen.findAllByText('Research session failed')).length).toBeGreaterThanOrEqual(
      1,
    );
    expect(screen.getByText('All configured search providers timed out.')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Cancel session' })).not.toBeInTheDocument();
  });

  it('renders not-found state for unknown session ID', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ code: 'NOT_FOUND', message: 'Missing session' }), {
          status: 404,
          headers: { 'Content-Type': 'application/json' },
        }),
      ),
    );

    renderSession('unknown-id');

    expect(await screen.findByText('Research session not found')).toBeInTheDocument();
  });
});
