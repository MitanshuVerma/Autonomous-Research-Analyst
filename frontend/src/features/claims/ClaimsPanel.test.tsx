import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import * as claimsApi from '@/api/claims';
import { ApiError } from '@/api/client';
import type { ClaimDetailResponse, ClaimsResponse } from '@/types/claim';
import { ClaimsPanel } from './ClaimsPanel';

vi.mock('@/api/claims', () => ({
  getClaims: vi.fn(),
  getClaimDetail: vi.fn(),
}));

const mockedGetClaims = vi.mocked(claimsApi.getClaims);
const mockedGetClaimDetail = vi.mocked(claimsApi.getClaimDetail);

function renderPanel(sessionId = 'sess-1') {
  const client = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
    },
  });

  return render(
    <QueryClientProvider client={client}>
      <ClaimsPanel sessionId={sessionId} />
    </QueryClientProvider>,
  );
}

const longClaimText =
  'In multi-tenant enterprise deployments with frequently changing internal compliance documentation, retrieval-augmented generation reduces stale answer rates when document chunking, metadata filtering, and hybrid lexical-semantic retrieval are properly tuned alongside periodic index validation checks.';

const sampleClaimsResponse: ClaimsResponse = {
  total_count: 3,
  claims: [
    {
      id: 'clm-1',
      session_id: 'sess-1',
      sub_question_id: 'sq_01',
      sub_question_text: 'When does RAG outperform fine-tuning on freshness?',
      claim_text: 'RAG updates knowledge via index refresh without retraining base weights.',
      claim_type: 'finding',
      aggregate_status: 'supported',
      verified: true,
      qualifications: ['Requires an active retrieval index.'],
      limitations: ['Does not measure serving latency.'],
      verification_rationale: 'Supported by full-text methods section.',
      linked_source_count: 2,
      linked_passage_count: 2,
      source_access_statuses: ['full_text_accessible', 'abstract_only'],
      created_at: '2026-12-31T14:00:00.000Z',
    },
    {
      id: 'clm-2',
      session_id: 'sess-1',
      sub_question_id: 'sq_01',
      sub_question_text: 'When does RAG outperform fine-tuning on freshness?',
      claim_text: longClaimText,
      claim_type: 'comparison',
      aggregate_status: 'needs_review',
      verified: false,
      qualifications: [],
      limitations: [],
      verification_rationale: null,
      linked_source_count: 1,
      linked_passage_count: 0,
      source_access_statuses: ['metadata_only'],
      created_at: '2026-12-31T14:05:00.000Z',
    },
    {
      id: 'clm-3',
      session_id: 'sess-1',
      sub_question_id: null,
      sub_question_text: null,
      claim_text: 'General observation not yet assigned to a sub-question.',
      claim_type: 'other',
      aggregate_status: 'unsupported',
      verified: true,
      qualifications: [],
      verification_rationale: null,
      linked_source_count: 0,
      linked_passage_count: 0,
      source_access_statuses: [],
      created_at: '2026-12-31T14:10:00.000Z',
    },
  ],
};

const sampleDetailResponse: ClaimDetailResponse = {
  ...sampleClaimsResponse.claims[0]!,
  evidence: [
    {
      id: 'ev-1',
      claim_id: 'clm-1',
      passage_id: 'psg-1',
      source_id: 'src-1',
      relation: 'supports',
      rationale: 'Directly states that knowledge updates swap the index without retraining.',
      evidence_span: 'swapping the document index without retraining',
      span_validated: true,
      passage: {
        id: 'psg-1',
        source_id: 'src-1',
        text: 'RAG enables updates by swapping the document index without retraining the generator.',
        passage_type: 'full_text',
        page_number: 2,
        section_title: 'Methods',
        paragraph_index: 3,
        start_offset: 100,
        end_offset: 184,
      },
      source: {
        id: 'src-1',
        title: 'RAG Original Paper',
        authors: ['Patrick Lewis'],
        publication_date: '2020-05-22',
        venue: 'NeurIPS',
        providers: ['arxiv'],
        canonical_url: 'https://arxiv.org/abs/2005.11401',
        access_status: 'full_text_accessible',
      },
    },
  ],
};

describe('ClaimsPanel (Phase 6)', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('shows an honest empty state when no claims are extracted yet', async () => {
    mockedGetClaims.mockResolvedValue({ claims: [], total_count: 0 });
    renderPanel();

    expect(await screen.findByText('No claims extracted yet')).toBeInTheDocument();
  });

  it('groups distinct claims by sub-question, shows unassigned fallback, pending verification badge, long text, and access labels', async () => {
    mockedGetClaims.mockResolvedValue(sampleClaimsResponse);
    renderPanel();

    // Grouped headings
    expect(
      await screen.findByText('When does RAG outperform fine-tuning on freshness?'),
    ).toBeInTheDocument();
    expect(screen.getByText('Unassigned claims')).toBeInTheDocument();
    expect(screen.getByText('sq_01')).toBeInTheDocument();

    // Pending verification is explicit and never disguised as confirmed
    expect(screen.getAllByText('Awaiting verification').length).toBeGreaterThanOrEqual(2);
    expect(screen.getByText('1 awaiting verification')).toBeInTheDocument();

    // All 5 aggregate status labels appear in the summary bar
    const summaryBar = screen.getByRole('group', { name: 'Filter claims by verification status' });
    expect(within(summaryBar).getByText('Supported')).toBeInTheDocument();
    expect(within(summaryBar).getByText('Contradicted')).toBeInTheDocument();
    expect(within(summaryBar).getByText('Unsupported')).toBeInTheDocument();
    expect(within(summaryBar).getByText('Disputed')).toBeInTheDocument();
    expect(within(summaryBar).getByText('Needs review')).toBeInTheDocument();

    // Long claim text renders completely intact
    expect(screen.getByText(longClaimText)).toBeInTheDocument();

    // Multiple source counts and access status badges
    expect(screen.getByText('2 sources')).toBeInTheDocument();
    expect(screen.getByText('Full text')).toBeInTheDocument();
    expect(screen.getByText('Abstract only')).toBeInTheDocument();
    expect(screen.getByText('Metadata only')).toBeInTheDocument();

    // Qualifications and limitations
    expect(screen.getByText('Requires an active retrieval index.')).toBeInTheDocument();
    expect(screen.getByText('Does not measure serving latency.')).toBeInTheDocument();
  });

  it('opens the passage inspection drawer and loads claim detail via getClaimDetail', async () => {
    mockedGetClaims.mockResolvedValue(sampleClaimsResponse);
    mockedGetClaimDetail.mockResolvedValue(sampleDetailResponse);
    renderPanel();

    await screen.findByText('When does RAG outperform fine-tuning on freshness?');
    const inspectButtons = screen.getAllByRole('button', { name: /Inspect passages/i });
    fireEvent.click(inspectButtons[0]!);

    const dialog = await screen.findByRole('dialog', { name: 'Claim passages' });
    await waitFor(() =>
      expect(mockedGetClaimDetail).toHaveBeenCalledWith('clm-1', expect.any(AbortSignal)),
    );

    expect(await within(dialog).findByText('RAG Original Paper')).toBeInTheDocument();
    expect(within(dialog).getByText('Supports')).toBeInTheDocument();
    expect(within(dialog).getByText('Full-text passage')).toBeInTheDocument();
    expect(
      within(dialog).getByText('swapping the document index without retraining', {
        selector: 'blockquote',
      }),
    ).toBeInTheDocument();
    expect(within(dialog).getByRole('link', { name: /RAG Original Paper/i })).toHaveAttribute(
      'href',
      'https://arxiv.org/abs/2005.11401',
    );

    fireEvent.keyDown(document, { key: 'Escape' });
    await waitFor(() =>
      expect(screen.queryByRole('dialog', { name: 'Claim passages' })).not.toBeInTheDocument(),
    );
  });

  it('renders an error state and retries fetching claims', async () => {
    mockedGetClaims
      .mockRejectedValueOnce(
        new ApiError({
          status: 500,
          code: 'SERVER_ERROR',
          message: 'Internal error',
          userMessage: 'Failed to retrieve claims from the backend.',
        }),
      )
      .mockResolvedValueOnce(sampleClaimsResponse);

    renderPanel();

    expect(await screen.findByText('Could not load claims')).toBeInTheDocument();
    expect(screen.getByText('Failed to retrieve claims from the backend.')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Try again/i }));
    expect(
      await screen.findByText('When does RAG outperform fine-tuning on freshness?'),
    ).toBeInTheDocument();
  });
});
