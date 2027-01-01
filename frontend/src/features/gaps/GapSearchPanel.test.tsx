import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import type { GapSearchSummary } from '@/types/gap';
import { GapSearchPanel } from './GapSearchPanel';

describe('GapSearchPanel (Phase 8)', () => {
  it('renders cleanly when no evidence gaps triggered a follow-up search', () => {
    const summary: GapSearchSummary = {
      ran: false,
      max_rounds: 2,
      rounds_completed: 0,
      stop_reason: 'no_gaps_detected',
      stopped_early: false,
      rounds: [
        {
          round_number: 0,
          queries: ['RAG vs fine-tuning enterprise QA'],
          note: 'Initial search round covered all planned sub-questions.',
        },
      ],
      gaps: [],
    };

    render(<GapSearchPanel summary={summary} />);

    expect(screen.getByText('Gap search did not run')).toBeInTheDocument();
    expect(screen.getByText('Round 0 · Initial search')).toBeInTheDocument();
    expect(
      screen.getByText(/No follow-up needed — no material evidence gaps were flagged/i),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/does not imply unlimited research or complete literature coverage/i),
    ).toBeInTheDocument();
  });

  it('shows one follow-up gap round with triggering gap and new sources/passages found', () => {
    const summary: GapSearchSummary = {
      ran: true,
      max_rounds: 2,
      rounds_completed: 1,
      stop_reason: 'all_gaps_resolved',
      stopped_early: false,
      rounds: [
        {
          round_number: 0,
          queries: ['RAG enterprise freshness'],
        },
        {
          round_number: 1,
          triggered_by_gap_ids: ['gap-1'],
          trigger_reason: 'No direct passages on hallucination trade-offs.',
          queries: ['RAG hallucination empirical comparison'],
          new_sources_found: 2,
          new_passages_found: 4,
        },
      ],
      gaps: [
        {
          id: 'gap-1',
          sub_question_id: 'sq_02',
          description: 'Missing empirical comparison of hallucination rates.',
          status: 'resolved',
          trigger_round: 0,
          resolution_note: 'Round 1 added two comparative studies.',
        },
      ],
    };

    render(<GapSearchPanel summary={summary} />);

    expect(screen.getByText('Gap search ran (1 round)')).toBeInTheDocument();
    expect(screen.getByText('Round 1 · Follow-up gap search')).toBeInTheDocument();
    expect(screen.getByText('2 new sources')).toBeInTheDocument();
    expect(screen.getByText('4 new passages')).toBeInTheDocument();
    expect(screen.getByText(/No direct passages on hallucination trade-offs/i)).toBeInTheDocument();
    expect(screen.getByText('Resolved')).toBeInTheDocument();
  });

  it('shows two gap rounds and unresolved gaps remaining after the round limit', () => {
    const summary: GapSearchSummary = {
      ran: true,
      max_rounds: 2,
      rounds_completed: 2,
      stop_reason: 'round_limit_reached',
      stopped_early: false,
      rounds: [
        { round_number: 0 },
        {
          round_number: 1,
          trigger_reason: 'Missing latency benchmarks.',
          new_sources_found: 1,
          new_passages_found: 2,
        },
        {
          round_number: 2,
          trigger_reason: 'Missing enterprise TCO data.',
          new_sources_found: 1,
          new_passages_found: 1,
        },
      ],
      gaps: [
        {
          id: 'gap-cost',
          sub_question_id: 'sq_03',
          description: 'No audited production TCO comparison found after two follow-up rounds.',
          status: 'unresolved',
          trigger_round: 1,
          resolution_note: 'Remains open due to lack of accessible full-text cost benchmarks.',
        },
      ],
    };

    render(<GapSearchPanel summary={summary} />);

    expect(screen.getByText('Gap search ran (2 rounds)')).toBeInTheDocument();
    expect(screen.getByText('Round 1 · Follow-up gap search')).toBeInTheDocument();
    expect(screen.getByText('Round 2 · Follow-up gap search')).toBeInTheDocument();
    expect(screen.getByText('1 unresolved gap')).toBeInTheDocument();
    expect(screen.getByText('Unresolved evidence gaps')).toBeInTheDocument();
    expect(
      screen.getByText(/No audited production TCO comparison found after two follow-up rounds/i),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/Stopped at the configured follow-up round limit/i),
    ).toBeInTheDocument();
  });

  it('explicitly indicates early stop when no useful new evidence is found', () => {
    const summary: GapSearchSummary = {
      ran: true,
      max_rounds: 2,
      rounds_completed: 1,
      stop_reason: 'no_new_evidence',
      stopped_early: true,
      rounds: [
        { round_number: 0 },
        {
          round_number: 1,
          trigger_reason: 'Insufficient sources on long-term maintenance cost.',
          new_sources_found: 0,
          new_passages_found: 0,
          stopped_early: true,
          stop_reason: 'no_new_evidence',
        },
      ],
      gaps: [
        {
          id: 'gap-maint',
          sub_question_id: 'sq_03',
          description: 'Long-term maintenance cost remains unverified.',
          status: 'unresolved',
          trigger_round: 0,
        },
      ],
    };

    render(<GapSearchPanel summary={summary} />);

    expect(screen.getByText('Stopped early')).toBeInTheDocument();
    expect(screen.getByText('Early stop')).toBeInTheDocument();
    expect(
      screen.getByText(/Stopped early — no useful new sources or passages were found/i),
    ).toBeInTheDocument();
    expect(screen.getByText('0 new sources')).toBeInTheDocument();
    expect(screen.getByText('0 new passages')).toBeInTheDocument();
  });
});
