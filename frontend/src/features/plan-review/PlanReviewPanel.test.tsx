import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { AppProviders } from '@/app/providers';
import { createQueryClient } from '@/app/queryClient';
import type { ResearchPlan } from '@/types/plan';
import { PlanReviewPanel } from './PlanReviewPanel';

function renderPlan(sessionId = 'sess-plan-1') {
  const client = createQueryClient();
  return render(
    <AppProviders client={client}>
      <PlanReviewPanel sessionId={sessionId} />
    </AppProviders>,
  );
}

const basePlan: ResearchPlan = {
  id: 'plan-1',
  session_id: 'sess-plan-1',
  version: 1,
  approved_at: null,
  created_at: '2026-12-31T14:00:00.000Z',
  plan_json: {
    research_question: 'When is RAG preferable to fine-tuning?',
    scope_assumptions: ['Focus on empirical studies.'],
    sub_questions: [
      {
        id: 'sq_01',
        question: 'How does knowledge update frequency affect RAG vs fine-tuning?',
        search_queries: ['RAG dynamic knowledge update'],
        source_types: ['academic', 'web'],
        inclusion_criteria: ['Empirical study'],
        exclusion_criteria: [],
        display_order: 0,
      },
      {
        id: 'sq_02',
        question: 'How do hallucination and grounding metrics compare?',
        search_queries: ['RAG hallucination grounding evaluation'],
        source_types: ['academic'],
        inclusion_criteria: [],
        exclusion_criteria: [],
        display_order: 1,
      },
      {
        id: 'sq_03',
        question: 'What are the cost and latency trade-offs in production?',
        search_queries: ['RAG vs fine-tuning cost latency'],
        source_types: ['academic', 'web'],
        inclusion_criteria: [],
        exclusion_criteria: [],
        display_order: 2,
      },
    ],
  },
};

describe('PlanReviewPanel (Phase 3)', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('edits, reorders, and saves plan via PUT without triggering approval', async () => {
    const updatedPlan: ResearchPlan = {
      ...basePlan,
      version: 2,
      plan_json: {
        ...basePlan.plan_json,
        sub_questions: [
          { ...basePlan.plan_json.sub_questions[1]!, display_order: 0 },
          {
            ...basePlan.plan_json.sub_questions[0]!,
            question: 'Updated first sub-question text here?',
            display_order: 1,
          },
          { ...basePlan.plan_json.sub_questions[2]!, display_order: 2 },
        ],
      },
    };

    const fetchSpy = vi
      .fn()
      .mockResolvedValueOnce(
        new Response(JSON.stringify(basePlan), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify(updatedPlan), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
      );
    vi.stubGlobal('fetch', fetchSpy);

    renderPlan();

    expect(await screen.findByText('Research plan')).toBeInTheDocument();
    expect(screen.getByText(/Searches begin/i)).toBeInTheDocument();

    const firstInput = screen.getByLabelText('Sub-question', {
      selector: '#sq-question-sq_01',
    });
    fireEvent.change(firstInput, { target: { value: 'Updated first sub-question text here?' } });

    // Move sub-question 2 up
    fireEvent.click(screen.getByRole('button', { name: 'Move sub-question 2 up' }));

    // Approve button must stay disabled while unsaved changes exist
    expect(screen.getByRole('button', { name: 'Approve plan' })).toBeDisabled();

    fireEvent.click(screen.getByRole('button', { name: 'Save plan' }));

    await waitFor(() => {
      expect(screen.getByText('Saved plan v2.')).toBeInTheDocument();
    });

    expect(fetchSpy).toHaveBeenCalledTimes(2);
    expect(fetchSpy.mock.calls[1]?.[1]?.method).toBe('PUT');
    expect(String(fetchSpy.mock.calls[1]?.[0])).not.toContain('approve-plan');
  });

  it('rejects saving an invalid plan with empty sub-question text', async () => {
    const fetchSpy = vi.fn().mockResolvedValueOnce(
      new Response(JSON.stringify(basePlan), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
    );
    vi.stubGlobal('fetch', fetchSpy);

    renderPlan();
    await screen.findByText('Research plan');

    const firstInput = screen.getByLabelText('Sub-question', {
      selector: '#sq-question-sq_01',
    });
    fireEvent.change(firstInput, { target: { value: 'No' } });
    fireEvent.click(screen.getByRole('button', { name: 'Save plan' }));

    expect(await screen.findByText(/at least 8 characters/i)).toBeInTheDocument();
    expect(fetchSpy).toHaveBeenCalledTimes(1);
  });

  it('requires explicit confirmation dialog to approve and prevents duplicate clicks', async () => {
    let resolveApprove!: (res: Response) => void;
    const approvePromise = new Promise<Response>((resolve) => {
      resolveApprove = resolve;
    });

    const approvedPlan: ResearchPlan = {
      ...basePlan,
      approved_at: '2026-12-31T15:00:00.000Z',
    };

    const fetchSpy = vi
      .fn()
      .mockResolvedValueOnce(
        new Response(JSON.stringify(basePlan), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
      )
      .mockReturnValueOnce(approvePromise);
    vi.stubGlobal('fetch', fetchSpy);

    renderPlan();
    await screen.findByText('Research plan');

    fireEvent.click(screen.getByRole('button', { name: 'Approve plan' }));
    const confirmBtn = await screen.findByRole('button', { name: 'Confirm & start searches' });
    expect(fetchSpy).toHaveBeenCalledTimes(1);

    fireEvent.click(confirmBtn);
    await waitFor(() => {
      expect(confirmBtn).toBeDisabled();
    });
    fireEvent.click(confirmBtn);
    expect(fetchSpy).toHaveBeenCalledTimes(2);

    resolveApprove(
      new Response(JSON.stringify({ plan: approvedPlan, session_status: 'searching' }), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
    );

    expect(await screen.findByText('Approved')).toBeInTheDocument();
    expect(screen.getByText(/this plan is now read-only/i)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Approve plan' })).not.toBeInTheDocument();
  });

  it('renders retry state when plan generation fails', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockImplementation(() =>
        Promise.resolve(
          new Response(JSON.stringify({ code: 'PLAN_FAILED', message: 'Planner timeout' }), {
            status: 500,
            headers: { 'Content-Type': 'application/json' },
          }),
        ),
      ),
    );

    renderPlan();

    expect(
      await screen.findByText('Plan generation unavailable', {}, { timeout: 3000 }),
    ).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Retry plan generation' })).toBeInTheDocument();
  });
});
