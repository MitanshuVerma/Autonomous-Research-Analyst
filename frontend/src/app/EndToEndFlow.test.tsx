import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { DEFAULT_SCOPE_CONFIG, type ResearchSession } from '@/types/session';
import type { ResearchPlan } from '@/types/plan';
import type { ResearchReportResponse } from '@/types/report';
import type { ClaimDetailResponse } from '@/types/claim';
import { AppProviders } from './providers';
import { createQueryClient } from './queryClient';
import { AppRouter } from './router';

const DEMO_QUESTION =
  'When is retrieval-augmented generation (RAG) preferable to fine-tuning for enterprise question answering, and what trade-offs should a team consider?';

const draftSession: ResearchSession = {
  id: 'sess-e2e-1',
  research_question: DEMO_QUESTION,
  status: 'awaiting_approval',
  scope_config: DEFAULT_SCOPE_CONFIG,
  current_stage: 'plan_ready',
  error_summary: null,
  created_at: '2026-12-31T14:00:00.000Z',
  updated_at: '2026-12-31T14:00:00.000Z',
  completed_at: null,
};

const searchingSession: ResearchSession = {
  ...draftSession,
  status: 'searching',
  current_stage: 'searching',
};

const planData: ResearchPlan = {
  id: 'plan-e2e-1',
  session_id: 'sess-e2e-1',
  version: 1,
  approved_at: null,
  created_at: '2026-12-31T14:00:00.000Z',
  plan_json: {
    research_question: DEMO_QUESTION,
    scope_assumptions: ['English sources only'],
    sub_questions: [
      {
        id: 'sq_01',
        question: 'How do knowledge update costs compare between RAG and fine-tuning?',
        search_queries: ['RAG vs fine-tuning updates'],
        source_types: ['academic'],
        inclusion_criteria: ['Peer-reviewed or technical benchmark'],
        exclusion_criteria: [],
        display_order: 0,
      },
      {
        id: 'sq_02',
        question: 'How do hallucination rates compare across benchmarks?',
        search_queries: ['RAG hallucination empirical'],
        source_types: ['academic'],
        inclusion_criteria: ['Direct grounding comparison'],
        exclusion_criteria: [],
        display_order: 1,
      },
      {
        id: 'sq_03',
        question: 'What serving latency and infrastructure costs arise in production?',
        search_queries: ['RAG serving latency enterprise'],
        source_types: ['academic', 'web'],
        inclusion_criteria: ['Measured cost or latency data'],
        exclusion_criteria: [],
        display_order: 2,
      },
    ],
  },
};

const reportData: ResearchReportResponse = {
  id: 'rpt-e2e-1',
  session_id: 'sess-e2e-1',
  title: 'RAG vs Fine-Tuning E2E Report',
  research_question: DEMO_QUESTION,
  version: 1,
  generated_at: '2026-12-31T14:15:00.000Z',
  sections: [
    {
      id: 'sec-1',
      kind: 'findings',
      title: 'Findings',
      blocks: [
        {
          id: 'blk-1',
          block_type: 'claim',
          claim_id: 'clm-e2e-1',
          claim_status: 'disputed',
          source_ids: ['src-1', 'src-2'],
          text: 'RAG eliminates hallucinations across all enterprise domains.',
        },
      ],
    },
  ],
  references: [
    {
      source_id: 'src-1',
      citation_key: '[1]',
      title: 'RAG Original Paper',
      authors: ['Patrick Lewis'],
      canonical_url: 'https://arxiv.org/abs/2005.11401',
      access_status: 'full_text_accessible',
    },
    {
      source_id: 'src-2',
      citation_key: '[2]',
      title: 'Abstract Comparison Study',
      authors: ['Oded Ovadia'],
      canonical_url: 'https://arxiv.org/abs/2312.05934',
      access_status: 'abstract_only',
    },
  ],
};

const claimDetailData: ClaimDetailResponse = {
  id: 'clm-e2e-1',
  session_id: 'sess-e2e-1',
  sub_question_id: 'sq_02',
  claim_text: 'RAG eliminates hallucinations across all enterprise domains.',
  claim_type: 'comparison',
  aggregate_status: 'disputed',
  verified: true,
  qualifications: [],
  verification_rationale: 'Conflicting evidence collected.',
  created_at: '2026-12-31T14:10:00.000Z',
  evidence: [
    {
      id: 'ev-1',
      claim_id: 'clm-e2e-1',
      passage_id: 'psg-1',
      source_id: 'src-1',
      relation: 'supports',
      rationale: 'Improves factuality on open-domain QA.',
      evidence_span: 'more factual language',
      span_validated: true,
      passage: {
        id: 'psg-1',
        source_id: 'src-1',
        text: 'RAG produces more factual language than parametric baselines.',
        passage_type: 'full_text',
        page_number: 5,
        section_title: 'Results',
        paragraph_index: 1,
        start_offset: null,
        end_offset: null,
      },
      source: {
        id: 'src-1',
        title: 'RAG Original Paper',
        authors: ['Patrick Lewis'],
        canonical_url: 'https://arxiv.org/abs/2005.11401',
        access_status: 'full_text_accessible',
      },
    },
    {
      id: 'ev-2',
      claim_id: 'clm-e2e-1',
      passage_id: 'psg-2',
      source_id: 'src-2',
      relation: 'contradicts',
      rationale: 'Errors still occur when retrieval is incomplete.',
      evidence_span: 'still exhibit errors',
      span_validated: true,
      passage: {
        id: 'psg-2',
        source_id: 'src-2',
        text: 'Systems still exhibit errors when retrieved passages are incomplete.',
        passage_type: 'abstract',
        page_number: null,
        section_title: 'Abstract',
        paragraph_index: 1,
        start_offset: null,
        end_offset: null,
      },
      source: {
        id: 'src-2',
        title: 'Abstract Comparison Study',
        authors: ['Oded Ovadia'],
        canonical_url: 'https://arxiv.org/abs/2312.05934',
        access_status: 'abstract_only',
      },
    },
  ],
};

class MockEventSource {
  static latest: MockEventSource | null = null;
  onopen: (() => void) | null = null;
  onmessage: ((event: MessageEvent) => void) | null = null;
  onerror: (() => void) | null = null;
  listeners: Record<string, Array<(event: MessageEvent) => void>> = {};
  closed = false;

  constructor(_url: string) {
    MockEventSource.latest = this;
  }

  addEventListener(type: string, cb: (event: MessageEvent) => void) {
    this.listeners[type] = this.listeners[type] ?? [];
    this.listeners[type].push(cb);
  }

  close() {
    this.closed = true;
  }

  emit(type: string, payload: Record<string, unknown>) {
    const evt = new MessageEvent(type, { data: JSON.stringify(payload) });
    for (const cb of this.listeners[type] ?? []) {
      cb(evt);
    }
  }
}

describe('End-to-end research flow (Phase 12)', () => {
  let approved = false;

  beforeEach(() => {
    approved = false;
    window.localStorage.clear();
    MockEventSource.latest = null;
    vi.stubGlobal('EventSource', MockEventSource);
    vi.stubGlobal(
      'fetch',
      vi.fn().mockImplementation((input: string, init?: RequestInit) => {
        if (input.includes('/api/v1/health')) {
          return Promise.resolve(
            new Response(JSON.stringify({ status: 'ok' }), {
              status: 200,
              headers: { 'Content-Type': 'application/json' },
            }),
          );
        }
        if (input.endsWith('/api/v1/sessions') && init?.method === 'POST') {
          return Promise.resolve(
            new Response(JSON.stringify(draftSession), {
              status: 201,
              headers: { 'Content-Type': 'application/json' },
            }),
          );
        }
        if (input.includes('/approve-plan')) {
          approved = true;
          return Promise.resolve(
            new Response(
              JSON.stringify({
                plan: { ...planData, approved_at: '2026-12-31T14:02:00.000Z' },
                session_status: 'searching',
              }),
              { status: 200, headers: { 'Content-Type': 'application/json' } },
            ),
          );
        }
        if (input.includes('/plan')) {
          return Promise.resolve(
            new Response(
              JSON.stringify(
                approved ? { ...planData, approved_at: '2026-12-31T14:02:00.000Z' } : planData,
              ),
              { status: 200, headers: { 'Content-Type': 'application/json' } },
            ),
          );
        }
        if (input.includes('/report')) {
          return Promise.resolve(
            new Response(JSON.stringify(reportData), {
              status: 200,
              headers: { 'Content-Type': 'application/json' },
            }),
          );
        }
        if (input.includes('/api/v1/claims/clm-e2e-1')) {
          return Promise.resolve(
            new Response(JSON.stringify(claimDetailData), {
              status: 200,
              headers: { 'Content-Type': 'application/json' },
            }),
          );
        }
        return Promise.resolve(
          new Response(JSON.stringify(approved ? searchingSession : draftSession), {
            status: 200,
            headers: { 'Content-Type': 'application/json' },
          }),
        );
      }),
    );
  });

  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it('walks question -> plan approval -> live progress -> report -> claim evidence inspector', async () => {
    window.history.pushState({}, 'Test', '/');
    const client = createQueryClient();
    render(
      <AppProviders client={client}>
        <AppRouter />
      </AppProviders>,
    );

    // 1. Submit demo research question
    fireEvent.change(screen.getByLabelText('Research question'), {
      target: { value: DEMO_QUESTION },
    });
    fireEvent.click(screen.getByRole('button', { name: /Create research plan/i }));

    // 2. Arrives on session overview, navigate to plan review and approve
    expect(await screen.findByRole('heading', { name: DEMO_QUESTION })).toBeInTheDocument();
    fireEvent.click(screen.getByRole('tab', { name: 'Plan review' }));
    expect(await screen.findByText(/How do knowledge update costs compare/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Approve plan/i }));
    fireEvent.click(screen.getByRole('button', { name: /Confirm & start search/i }));

    await waitFor(() => expect(approved).toBe(true));

    // 3. Return to Overview and verify live SSE event stream renders genuine stage events
    fireEvent.click(screen.getByRole('tab', { name: 'Overview' }));
    await waitFor(() => expect(MockEventSource.latest).not.toBeNull());
    act(() => {
      MockEventSource.latest?.onopen?.();
      MockEventSource.latest?.emit('source.added', {
        id: 'ev-1',
        sequence: 1,
        event_type: 'source.added',
        timestamp: '2026-12-31T14:03:00.000Z',
        counts: { sources: 2, passages: 2 },
      });
    });
    expect(await screen.findByText('Source added')).toBeInTheDocument();
    expect(screen.getByText('Live stream')).toBeInTheDocument();

    // 4. Open Report tab, click factual claim strictly by claim_id, verify both sides appear
    fireEvent.click(screen.getByRole('tab', { name: 'Report' }));
    const claimBtn = await screen.findByRole('button', {
      name: /RAG eliminates hallucinations across all enterprise domains/i,
    });
    fireEvent.click(claimBtn);

    const dialog = await screen.findByRole('dialog', { name: 'Evidence inspector' });
    expect(await within(dialog).findByText('Supporting passages')).toBeInTheDocument();
    expect(within(dialog).getByText('Contradicting passages')).toBeInTheDocument();
    expect(within(dialog).getByText(/full paper was not checked/i)).toBeInTheDocument();

    // 5. Escape closes inspector cleanly
    fireEvent.keyDown(document, { key: 'Escape' });
    await waitFor(() =>
      expect(screen.queryByRole('dialog', { name: 'Evidence inspector' })).not.toBeInTheDocument(),
    );
  });
});
