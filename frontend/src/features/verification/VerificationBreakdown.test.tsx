import { fireEvent, render, screen, within } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import type { ClaimDetailResponse, ClaimRecord } from '@/types/claim';
import { VerificationBreakdown } from './VerificationBreakdown';
import { VerificationSummaryBar } from './VerificationSummaryBar';

const allStatusClaims: ClaimRecord[] = [
  {
    id: 'c-sup',
    session_id: 's1',
    sub_question_id: 'sq_01',
    claim_text: 'Supported claim text.',
    claim_type: 'finding',
    aggregate_status: 'supported',
    verified: true,
    qualifications: [],
    verification_rationale: 'Direct support.',
    created_at: '2026-12-31T14:00:00.000Z',
  },
  {
    id: 'c-con',
    session_id: 's1',
    sub_question_id: 'sq_01',
    claim_text: 'Contradicted claim text.',
    claim_type: 'finding',
    aggregate_status: 'contradicted',
    verified: true,
    qualifications: [],
    verification_rationale: 'Directly refuted.',
    created_at: '2026-12-31T14:00:00.000Z',
  },
  {
    id: 'c-uns',
    session_id: 's1',
    sub_question_id: 'sq_01',
    claim_text: 'Unsupported claim text.',
    claim_type: 'finding',
    aggregate_status: 'unsupported',
    verified: true,
    qualifications: [],
    verification_rationale: 'No direct evidence.',
    created_at: '2026-12-31T14:00:00.000Z',
  },
  {
    id: 'c-dis',
    session_id: 's1',
    sub_question_id: 'sq_01',
    claim_text: 'Disputed claim text.',
    claim_type: 'comparison',
    aggregate_status: 'disputed',
    verified: true,
    qualifications: [],
    verification_rationale: 'Conflicting evidence.',
    created_at: '2026-12-31T14:00:00.000Z',
  },
  {
    id: 'c-rev',
    session_id: 's1',
    sub_question_id: 'sq_01',
    claim_text: 'Needs review claim text.',
    claim_type: 'other',
    aggregate_status: 'needs_review',
    verified: true,
    qualifications: [],
    verification_rationale: 'Ambiguous evidence.',
    created_at: '2026-12-31T14:00:00.000Z',
  },
];

const disputedDetail: ClaimDetailResponse = {
  id: 'c-disputed-detail',
  session_id: 's1',
  sub_question_id: 'sq_01',
  claim_text: 'RAG universally eliminates hallucinations across all enterprise domains.',
  claim_type: 'comparison',
  aggregate_status: 'disputed',
  verified: true,
  qualifications: [],
  verification_rationale:
    'Full-text evidence shows factuality gains over baselines, while abstract evidence notes residual errors.',
  created_at: '2026-12-31T14:00:00.000Z',
  evidence: [
    {
      id: 'ev-sup',
      claim_id: 'c-disputed-detail',
      passage_id: 'psg-sup',
      source_id: 'src-full',
      relation: 'supports',
      rationale: 'Improves factuality over parametric baseline.',
      evidence_span: 'more specific, diverse, and factual language',
      span_validated: true,
      passage: {
        id: 'psg-sup',
        source_id: 'src-full',
        text: 'RAG generates more specific, diverse, and factual language than parametric baselines.',
        passage_type: 'full_text',
        page_number: 5,
        section_title: 'Results',
        paragraph_index: 1,
        start_offset: 10,
        end_offset: 96,
      },
      source: {
        id: 'src-full',
        title: 'Full Text RAG Paper',
        authors: ['Patrick Lewis'],
        publication_date: '2020-05-22',
        venue: 'NeurIPS',
        providers: ['arxiv'],
        canonical_url: 'https://arxiv.org/abs/2005.11401',
        access_status: 'full_text_accessible',
      },
    },
    {
      id: 'ev-con',
      claim_id: 'c-disputed-detail',
      passage_id: 'psg-con',
      source_id: 'src-abs',
      relation: 'contradicts',
      rationale: 'Errors remain when retrieval is incomplete.',
      evidence_span: 'FABRICATED QUOTE NOT IN PASSAGE',
      span_validated: false,
      passage: {
        id: 'psg-con',
        source_id: 'src-abs',
        text: 'Systems still exhibit errors when retrieved passages are incomplete.',
        passage_type: 'abstract',
        page_number: null,
        section_title: 'Abstract',
        paragraph_index: 1,
        start_offset: null,
        end_offset: null,
      },
      source: {
        id: 'src-abs',
        title: 'Abstract Only Comparison',
        authors: ['Oded Ovadia'],
        publication_date: '2024-01-08',
        venue: 'arXiv',
        providers: ['arxiv'],
        canonical_url: 'https://arxiv.org/abs/2312.05934',
        access_status: 'abstract_only',
      },
    },
    {
      id: 'ev-unclear',
      claim_id: 'c-disputed-detail',
      passage_id: 'psg-unc',
      source_id: 'src-abs',
      relation: 'unclear',
      rationale: 'Passage is ambiguous on hallucination frequency.',
      evidence_span: 'ambiguous span even if marked true',
      span_validated: true,
      passage: {
        id: 'psg-unc',
        source_id: 'src-abs',
        text: 'Evaluation depends on benchmark design.',
        passage_type: 'snippet',
        page_number: null,
        section_title: null,
        paragraph_index: null,
        start_offset: null,
        end_offset: null,
      },
      source: {
        id: 'src-abs',
        title: 'Evaluation Snippet',
        authors: [],
        publication_date: null,
        venue: null,
        providers: ['web'],
        canonical_url: null,
        access_status: 'metadata_only',
      },
    },
    {
      id: 'ev-mention',
      claim_id: 'c-disputed-detail',
      passage_id: 'psg-m',
      source_id: 'src-full',
      relation: 'mentions_only',
      rationale: 'Mentions enterprise QA without testing claims.',
      evidence_span: null,
      span_validated: false,
      passage: {
        id: 'psg-m',
        source_id: 'src-full',
        text: 'Enterprise QA is a common deployment scenario.',
        passage_type: 'full_text',
        page_number: 1,
        section_title: 'Intro',
        paragraph_index: 0,
        start_offset: null,
        end_offset: null,
      },
      source: {
        id: 'src-full',
        title: 'Full Text RAG Paper',
        authors: ['Patrick Lewis'],
        publication_date: '2020-05-22',
        venue: 'NeurIPS',
        providers: ['arxiv'],
        canonical_url: 'https://arxiv.org/abs/2005.11401',
        access_status: 'full_text_accessible',
      },
    },
    {
      id: 'ev-unrel',
      claim_id: 'c-disputed-detail',
      passage_id: 'psg-u',
      source_id: 'src-full',
      relation: 'unrelated',
      rationale: 'Concerns translation rather than QA.',
      evidence_span: null,
      span_validated: false,
      passage: {
        id: 'psg-u',
        source_id: 'src-full',
        text: 'Machine translation benchmarks use BLEU.',
        passage_type: 'full_text',
        page_number: 9,
        section_title: 'Appendix',
        paragraph_index: 0,
        start_offset: null,
        end_offset: null,
      },
      source: {
        id: 'src-full',
        title: 'Full Text RAG Paper',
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

describe('Verification UI (Phase 7)', () => {
  it('renders all 5 aggregate statuses with counts and triggers filtering in VerificationSummaryBar', () => {
    const onFilterChange = vi.fn();
    render(
      <VerificationSummaryBar
        claims={allStatusClaims}
        activeFilter="all"
        onFilterChange={onFilterChange}
      />,
    );

    expect(screen.getByText('Supported')).toBeInTheDocument();
    expect(screen.getByText('Contradicted')).toBeInTheDocument();
    expect(screen.getByText('Unsupported')).toBeInTheDocument();
    expect(screen.getByText('Disputed')).toBeInTheDocument();
    expect(screen.getByText('Needs review')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Disputed/i }));
    expect(onFilterChange).toHaveBeenCalledWith('disputed');
  });

  it('groups supporting, contradicting, and other passages separately, preserves disagreement, and handles validated vs invalid spans', () => {
    render(<VerificationBreakdown claim={disputedDetail} />);

    // Disagreement preserved prominently
    expect(screen.getByText(/Evidence disagreement preserved/i)).toBeInTheDocument();

    // Supporting group contains validated excerpt in blockquote
    const supportingSection = screen.getByRole('region', { name: 'Supporting passages' });
    expect(within(supportingSection).getByText('Supports')).toBeInTheDocument();
    expect(
      within(supportingSection).getByText(/Validated excerpt \(matches stored passage\)/i),
    ).toBeInTheDocument();
    expect(
      within(supportingSection).getByText('more specific, diverse, and factual language', {
        selector: 'blockquote',
      }),
    ).toBeInTheDocument();

    // Contradicting group hides unvalidated quote and flags abstract-only caveat
    const contradictingSection = screen.getByRole('region', { name: 'Contradicting passages' });
    expect(within(contradictingSection).getByText('Contradicts')).toBeInTheDocument();
    expect(
      within(contradictingSection).queryByText('FABRICATED QUOTE NOT IN PASSAGE'),
    ).not.toBeInTheDocument();
    expect(
      within(contradictingSection).getByText(/not validated against the stored passage text/i),
    ).toBeInTheDocument();
    expect(
      within(contradictingSection).getByText(/full paper was not checked/i),
    ).toBeInTheDocument();

    // Other assessed passages include unclear, mentions_only, unrelated, and reject mismatched span even when span_validated=true
    const otherSection = screen.getByRole('region', { name: 'Other assessed passages' });
    expect(within(otherSection).getByText('Unclear')).toBeInTheDocument();
    expect(within(otherSection).getByText('Mentions only')).toBeInTheDocument();
    expect(within(otherSection).getByText('Unrelated')).toBeInTheDocument();
    expect(
      within(otherSection).queryByText('ambiguous span even if marked true'),
    ).not.toBeInTheDocument();
  });

  it('clarifies that supported means supported by collected passages, not guaranteed true', () => {
    render(
      <VerificationBreakdown
        claim={{
          ...allStatusClaims[0]!,
          evidence: [],
        }}
      />,
    );

    expect(
      screen.getByText(/does not guarantee universal truth or complete literature coverage/i),
    ).toBeInTheDocument();
    expect(screen.getByText('No linked passages yet')).toBeInTheDocument();
  });
});
