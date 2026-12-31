import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { AppProviders } from '@/app/providers';
import { createQueryClient } from '@/app/queryClient';
import { ResearchHomePage } from './ResearchHomePage';
import { DEMO_RESEARCH_QUESTION, MAX_QUESTION_LENGTH, validateResearchForm } from './validation';
import { DEFAULT_SCOPE_CONFIG, type ResearchSession } from '@/types/session';

function renderHome() {
  const client = createQueryClient();
  return render(
    <AppProviders client={client}>
      <MemoryRouter initialEntries={['/']}>
        <ResearchHomePage />
      </MemoryRouter>
    </AppProviders>,
  );
}

describe('ResearchHomePage (Phase 2)', () => {
  beforeEach(() => {
    window.localStorage.clear();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('rejects empty, too-short, and overlong questions', () => {
    expect(validateResearchForm('   ', DEFAULT_SCOPE_CONFIG).question).toMatch(/enter a research/i);
    expect(validateResearchForm('RAG?', DEFAULT_SCOPE_CONFIG).question).toMatch(/at least/i);
    expect(
      validateResearchForm('a'.repeat(MAX_QUESTION_LENGTH + 1), DEFAULT_SCOPE_CONFIG).question,
    ).toMatch(/under/i);
    expect(validateResearchForm(DEMO_RESEARCH_QUESTION, DEFAULT_SCOPE_CONFIG)).toEqual({});
  });

  it('validates invalid date ranges and empty source types', () => {
    const errors = validateResearchForm(DEMO_RESEARCH_QUESTION, {
      ...DEFAULT_SCOPE_CONFIG,
      date_from: '2025-05-01',
      date_to: '2024-01-01',
      source_types: [],
    });
    expect(errors.dateRange).toMatch(/on or before/i);
    expect(errors.sourceTypes).toMatch(/at least one/i);
  });

  it('shows inline validation error on empty submit without calling API', async () => {
    const fetchSpy = vi.fn();
    vi.stubGlobal('fetch', fetchSpy);

    renderHome();
    fireEvent.click(screen.getByRole('button', { name: 'Create research plan' }));

    expect(
      await screen.findByText(/enter a research question before creating/i),
    ).toBeInTheDocument();
    expect(fetchSpy).not.toHaveBeenCalled();
  });

  it('submits valid question and bookmarks the created session ID', async () => {
    const mockSession: ResearchSession = {
      id: 'sess-001',
      research_question: DEMO_RESEARCH_QUESTION,
      status: 'planning',
      scope_config: DEFAULT_SCOPE_CONFIG,
      current_stage: 'planning',
      error_summary: null,
      created_at: '2026-12-31T14:00:00.000Z',
      updated_at: '2026-12-31T14:00:00.000Z',
      completed_at: null,
    };

    const fetchSpy = vi.fn().mockResolvedValue(
      new Response(JSON.stringify(mockSession), {
        status: 201,
        headers: { 'Content-Type': 'application/json' },
      }),
    );
    vi.stubGlobal('fetch', fetchSpy);

    renderHome();
    fireEvent.click(screen.getByRole('button', { name: 'Use example question' }));
    fireEvent.click(screen.getByRole('button', { name: 'Create research plan' }));

    await waitFor(() => {
      expect(fetchSpy).toHaveBeenCalledTimes(1);
    });
    const saved = JSON.parse(window.localStorage.getItem('veritas.recent_sessions.v1') ?? '[]');
    expect(saved[0]?.id).toBe('sess-001');
  });

  it('shows API error cleanly when session creation fails', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ code: 'SERVER_ERROR', message: 'Boom' }), {
          status: 500,
          headers: { 'Content-Type': 'application/json' },
        }),
      ),
    );

    renderHome();
    fireEvent.click(screen.getByRole('button', { name: 'Use example question' }));
    fireEvent.click(screen.getByRole('button', { name: 'Create research plan' }));

    expect(await screen.findByText('Could not create session')).toBeInTheDocument();
  });
});
