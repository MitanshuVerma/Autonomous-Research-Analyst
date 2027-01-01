import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import * as claimsApi from '@/api/claims';
import { ApiError } from '@/api/client';
import * as followUpsApi from '@/api/followUps';
import type { ClaimDetailResponse } from '@/types/claim';
import type { AskFollowUpResponse } from '@/types/followUp';
import { ExportMarkdownButton } from './ExportMarkdownButton';
import { FollowUpPanel } from './FollowUpPanel';

vi.mock('@/api/followUps', () => ({
  askFollowUp: vi.fn(),
  exportReportMarkdown: vi.fn(),
}));

vi.mock('@/api/claims', () => ({
  getClaimDetail: vi.fn(),
}));

const mockedAskFollowUp = vi.mocked(followUpsApi.askFollowUp);
const mockedExportMarkdown = vi.mocked(followUpsApi.exportReportMarkdown);
const mockedGetClaimDetail = vi.mocked(claimsApi.getClaimDetail);

function renderWithClient(node: React.ReactElement) {
  const client = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
    },
  });
  return render(<QueryClientProvider client={client}>{node}</QueryClientProvider>);
}

const groundedResponse: AskFollowUpResponse = {
  id: 'fu-1',
  session_id: 'sess-a',
  question: 'How does RAG handle updates?',
  answer_blocks: ['RAG updates knowledge by refreshing the document index.'],
  citations: [
    {
      claim_id: 'clm-1',
      label: '[claim-1]',
      claim_status: 'supported',
      relation: 'supports',
    },
    {
      claim_id: 'clm-2',
      label: '[claim-2]',
      claim_status: 'disputed',
      relation: 'contradicts',
    },
  ],
  insufficient_evidence: false,
  has_contradictory_evidence: true,
  used_new_search: false,
  created_at: '2026-12-31T16:00:00.000Z',
};

const insufficientResponse: AskFollowUpResponse = {
  id: 'fu-2',
  session_id: 'sess-a',
  question: 'What was 2028 revenue?',
  answer_blocks: ['No collected source provides revenue figures.'],
  citations: [],
  insufficient_evidence: true,
  has_contradictory_evidence: false,
  used_new_search: false,
  created_at: '2026-12-31T16:01:00.000Z',
};

const sampleClaimDetail: ClaimDetailResponse = {
  id: 'clm-2',
  session_id: 'sess-a',
  sub_question_id: 'sq_02',
  claim_text: 'Disputed claim statement.',
  claim_type: 'comparison',
  aggregate_status: 'disputed',
  verified: true,
  qualifications: [],
  verification_rationale: 'Both sides exist.',
  created_at: '2026-12-31T15:00:00.000Z',
  evidence: [],
};

describe('FollowUpPanel & ExportMarkdownButton (Phase 11)', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders grounded answer with contradictory evidence preserved and opens inspector by claim_id', async () => {
    mockedAskFollowUp.mockResolvedValue(groundedResponse);
    mockedGetClaimDetail.mockResolvedValue(sampleClaimDetail);

    renderWithClient(<FollowUpPanel sessionId="sess-a" />);

    fireEvent.change(screen.getByLabelText('Follow-up question'), {
      target: { value: 'How does RAG handle updates?' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Ask follow-up/i }));

    expect(
      await screen.findByText('RAG updates knowledge by refreshing the document index.'),
    ).toBeInTheDocument();
    expect(screen.getByText('Contradictory evidence preserved')).toBeInTheDocument();
    expect(screen.getByText('Answered from stored passages only')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /\[claim-2\]/i }));
    await waitFor(() =>
      expect(mockedGetClaimDetail).toHaveBeenCalledWith('clm-2', expect.any(AbortSignal)),
    );
    const dialog = await screen.findByRole('dialog', { name: 'Evidence inspector' });
    expect(await within(dialog).findByText('Disputed claim statement.')).toBeInTheDocument();
  });

  it('displays insufficient evidence in this research set distinctly', async () => {
    mockedAskFollowUp.mockResolvedValue(insufficientResponse);
    renderWithClient(<FollowUpPanel sessionId="sess-a" />);

    fireEvent.change(screen.getByLabelText('Follow-up question'), {
      target: { value: 'What was 2028 revenue?' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Ask follow-up/i }));

    expect(
      await screen.findByText('Insufficient evidence in this research set'),
    ).toBeInTheDocument();
    expect(
      screen.getByText(
        /Insufficient evidence in this research set to establish a reliable answer/i,
      ),
    ).toBeInTheDocument();
  });

  it('keeps follow-up history isolated per session ID', async () => {
    mockedAskFollowUp.mockResolvedValue(groundedResponse);
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });

    const { rerender } = render(
      <QueryClientProvider client={client}>
        <FollowUpPanel sessionId="sess-a" />
      </QueryClientProvider>,
    );

    fireEvent.change(screen.getByLabelText('Follow-up question'), {
      target: { value: 'How does RAG handle updates?' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Ask follow-up/i }));

    expect(
      await screen.findByText('RAG updates knowledge by refreshing the document index.'),
    ).toBeInTheDocument();

    rerender(
      <QueryClientProvider client={client}>
        <FollowUpPanel sessionId="sess-b" />
      </QueryClientProvider>,
    );

    expect(
      screen.queryByText('RAG updates knowledge by refreshing the document index.'),
    ).not.toBeInTheDocument();
  });

  it('triggers Markdown download only after success and shows error on failure', async () => {
    const originalCreate = URL.createObjectURL;
    const originalRevoke = URL.revokeObjectURL;
    const createObjectUrlSpy = vi.fn().mockReturnValue('blob:mock-report');
    const revokeObjectUrlSpy = vi.fn();
    Object.defineProperty(URL, 'createObjectURL', {
      configurable: true,
      writable: true,
      value: createObjectUrlSpy,
    });
    Object.defineProperty(URL, 'revokeObjectURL', {
      configurable: true,
      writable: true,
      value: revokeObjectUrlSpy,
    });
    const anchorClickSpy = vi
      .spyOn(HTMLAnchorElement.prototype, 'click')
      .mockImplementation(() => {});

    mockedExportMarkdown
      .mockResolvedValueOnce({ filename: 'report.md', markdown: '# Report' })
      .mockRejectedValueOnce(
        new ApiError({
          status: 500,
          code: 'EXPORT_FAILED',
          message: 'Server error',
          userMessage: 'Failed to export Markdown report.',
        }),
      );

    renderWithClient(<ExportMarkdownButton sessionId="sess-a" />);

    fireEvent.click(screen.getByRole('button', { name: /Export Markdown/i }));
    await waitFor(() => expect(createObjectUrlSpy).toHaveBeenCalledTimes(1));
    expect(anchorClickSpy).toHaveBeenCalledTimes(1);
    expect(revokeObjectUrlSpy).toHaveBeenCalledTimes(1);

    // Second click fails: must NOT trigger another download
    fireEvent.click(screen.getByRole('button', { name: /Export Markdown/i }));
    expect(await screen.findByText('Failed to export Markdown report.')).toBeInTheDocument();
    expect(anchorClickSpy).toHaveBeenCalledTimes(1);

    Object.defineProperty(URL, 'createObjectURL', {
      configurable: true,
      writable: true,
      value: originalCreate,
    });
    Object.defineProperty(URL, 'revokeObjectURL', {
      configurable: true,
      writable: true,
      value: originalRevoke,
    });
    anchorClickSpy.mockRestore();
  });
});
