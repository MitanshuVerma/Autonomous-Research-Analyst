import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import * as claimsApi from '@/api/claims';
import { ApiError } from '@/api/client';
import * as reportsApi from '@/api/reports';
import type { ClaimDetailResponse } from '@/types/claim';
import type { ResearchReportResponse } from '@/types/report';
import { ReportPanel } from './ReportPanel';

vi.mock('@/api/reports', () => ({
  getReport: vi.fn(),
}));

vi.mock('@/api/claims', () => ({
  getClaimDetail: vi.fn(),
}));

const mockedGetReport = vi.mocked(reportsApi.getReport);
const mockedGetClaimDetail = vi.mocked(claimsApi.getClaimDetail);

function renderReport(sessionId = 'sess-1') {
  const client = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
    },
  });

  return render(
    <QueryClientProvider client={client}>
      <ReportPanel sessionId={sessionId} />
    </QueryClientProvider>,
  );
}

const sampleReport: ResearchReportResponse = {
  id: 'rpt-1',
  session_id: 'sess-1',
  title: 'RAG vs Fine-Tuning Report',
  research_question: 'When is RAG preferable to fine-tuning?',
  version: 1,
  generated_at: '2026-12-31T16:00:00.000Z',
  sections: [
    {
      id: 's1',
      kind: 'executive_summary',
      title: 'Executive summary',
      blocks: [{ id: 'b1', block_type: 'paragraph', text: 'Summary paragraph text.' }],
    },
    {
      id: 's2',
      kind: 'scope_method',
      title: 'Scope & method',
      blocks: [{ id: 'b2', block_type: 'paragraph', text: 'Method paragraph text.' }],
    },
    {
      id: 's3',
      kind: 'findings',
      title: 'Findings',
      blocks: [
        {
          id: 'b3',
          block_type: 'claim',
          claim_id: 'clm-disputed',
          claim_status: 'disputed',
          source_ids: ['src-1', 'src-2'],
          text: 'RAG universally eliminates hallucinations.',
        },
        {
          id: 'b4',
          block_type: 'claim',
          claim_id: 'clm-invalid',
          claim_status: 'supported',
          source_ids: [],
          text: 'Claim whose backend ID no longer resolves.',
        },
      ],
    },
    {
      id: 's4',
      kind: 'agreements_disagreements',
      title: 'Agreements & disagreements',
      blocks: [{ id: 'b5', block_type: 'paragraph', text: 'Disagreements text.' }],
    },
    {
      id: 's5',
      kind: 'gaps_limitations',
      title: 'Gaps & limitations',
      blocks: [{ id: 'b6', block_type: 'paragraph', text: 'Limitations text.' }],
    },
    {
      id: 's6',
      kind: 'conclusion',
      title: 'Conclusion',
      blocks: [{ id: 'b7', block_type: 'paragraph', text: 'Conclusion text.' }],
    },
  ],
  references: [
    {
      source_id: 'src-1',
      citation_key: '[1]',
      title: 'RAG Full-Text Paper',
      authors: ['Patrick Lewis'],
      venue: 'NeurIPS',
      publication_date: '2020-05-22',
      canonical_url: 'https://arxiv.org/abs/2005.11401',
      access_status: 'full_text_accessible',
    },
    {
      source_id: 'src-2',
      citation_key: '[2]',
      title: 'Abstract Only Comparison',
      authors: ['Oded Ovadia'],
      canonical_url: null,
      access_status: 'abstract_only',
    },
  ],
};

const disputedClaimDetail: ClaimDetailResponse = {
  id: 'clm-disputed',
  session_id: 'sess-1',
  sub_question_id: 'sq_02',
  claim_text: 'RAG universally eliminates hallucinations.',
  claim_type: 'comparison',
  aggregate_status: 'disputed',
  verified: true,
  qualifications: [],
  verification_rationale: 'Both supporting and contradicting passages were collected.',
  created_at: '2026-12-31T15:00:00.000Z',
  evidence: [
    {
      id: 'ev-1',
      claim_id: 'clm-disputed',
      passage_id: 'psg-1',
      source_id: 'src-1',
      relation: 'supports',
      rationale: 'Improves factuality over baseline.',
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
        title: 'RAG Full-Text Paper',
        authors: ['Patrick Lewis'],
        canonical_url: 'https://arxiv.org/abs/2005.11401',
        access_status: 'full_text_accessible',
      },
    },
    {
      id: 'ev-2',
      claim_id: 'clm-disputed',
      passage_id: 'psg-2',
      source_id: 'src-2',
      relation: 'contradicts',
      rationale: 'Residual errors occur when retrieval fails.',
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
        title: 'Abstract Only Comparison',
        authors: ['Oded Ovadia'],
        canonical_url: null,
        access_status: 'abstract_only',
      },
    },
  ],
};

describe('ReportPanel & EvidenceInspectorDrawer (Phase 9)', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders full report section hierarchy, references, abstract-only caveat, and missing source link state', async () => {
    mockedGetReport.mockResolvedValue(sampleReport);
    renderReport();

    expect(
      await screen.findByRole('heading', { name: 'RAG vs Fine-Tuning Report' }),
    ).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Executive summary' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Scope & method' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Findings' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Agreements & disagreements' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Gaps & limitations' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Conclusion' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'References' })).toBeInTheDocument();

    expect(
      screen.getByText(/Abstract only — full paper text was not checked/i),
    ).toBeInTheDocument();
    expect(screen.getByText('Source link unavailable')).toBeInTheDocument();
  });

  it('clicking a factual report claim opens the inspector strictly by claim_id, shows both sides, keeps it selected, and closes on Escape', async () => {
    mockedGetReport.mockResolvedValue(sampleReport);
    mockedGetClaimDetail.mockResolvedValue(disputedClaimDetail);
    renderReport();

    const claimButton = await screen.findByRole('button', {
      name: /RAG universally eliminates hallucinations/i,
    });
    expect(claimButton).toHaveAttribute('aria-pressed', 'false');

    fireEvent.click(claimButton);

    await waitFor(() =>
      expect(mockedGetClaimDetail).toHaveBeenCalledWith('clm-disputed', expect.any(AbortSignal)),
    );
    expect(claimButton).toHaveAttribute('aria-pressed', 'true');

    const dialog = await screen.findByRole('dialog', { name: 'Evidence inspector' });
    expect(await within(dialog).findByText('Supporting passages')).toBeInTheDocument();
    expect(within(dialog).getByText('Contradicting passages')).toBeInTheDocument();
    expect(within(dialog).getByText(/Evidence disagreement preserved/i)).toBeInTheDocument();
    expect(within(dialog).getByText(/full paper was not checked/i)).toBeInTheDocument();

    fireEvent.keyDown(document, { key: 'Escape' });
    await waitFor(() =>
      expect(screen.queryByRole('dialog', { name: 'Evidence inspector' })).not.toBeInTheDocument(),
    );
    expect(claimButton).toHaveAttribute('aria-pressed', 'false');
  });

  it('syncs report block status with the authoritative claim API response when different', async () => {
    mockedGetReport.mockResolvedValue(sampleReport);
    mockedGetClaimDetail.mockResolvedValue({
      ...disputedClaimDetail,
      id: 'clm-invalid',
      claim_text: 'Claim whose backend ID no longer resolves.',
      aggregate_status: 'contradicted',
    });
    renderReport();

    const claimButton = await screen.findByRole('button', {
      name: /Claim whose backend ID no longer resolves/i,
    });
    expect(within(claimButton).getByText('Supported')).toBeInTheDocument();

    fireEvent.click(claimButton);

    expect(await within(claimButton).findByText('Contradicted')).toBeInTheDocument();
    expect(within(claimButton).getByText(/synced with latest verification/i)).toBeInTheDocument();
  });

  it('shows an honest error state when a claim_id returns 404 from the evidence API', async () => {
    mockedGetReport.mockResolvedValue(sampleReport);
    mockedGetClaimDetail.mockRejectedValue(
      new ApiError({
        status: 404,
        code: 'CLAIM_NOT_FOUND',
        message: 'Not found',
        userMessage: 'No claim record was found for clm-invalid.',
      }),
    );
    renderReport();

    const claimButton = await screen.findByRole('button', {
      name: /Claim whose backend ID no longer resolves/i,
    });
    fireEvent.click(claimButton);

    const dialog = await screen.findByRole('dialog', { name: 'Evidence inspector' });
    expect(await within(dialog).findByText('Claim evidence not found')).toBeInTheDocument();
    expect(
      within(dialog).getByText('No claim record was found for clm-invalid.'),
    ).toBeInTheDocument();
  });

  it('renders Markdown fallback safely when no structured sections are returned', async () => {
    mockedGetReport.mockResolvedValue({
      ...sampleReport,
      sections: [],
      markdown_fallback: '# Fallback Report\n\nPlain markdown body.',
    });
    renderReport();

    expect(await screen.findByText('Report text (Markdown fallback)')).toBeInTheDocument();
    expect(screen.getByText('Unstructured fallback')).toBeInTheDocument();
    expect(screen.getByText(/Plain markdown body\./)).toBeInTheDocument();
  });
});
