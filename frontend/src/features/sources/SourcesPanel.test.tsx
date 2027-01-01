import { fireEvent, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { AppProviders } from '@/app/providers';
import { createQueryClient } from '@/app/queryClient';
import type { SourcesResponse } from '@/types/source';
import { SourcesPanel } from './SourcesPanel';

function renderSources() {
  const client = createQueryClient();
  return render(
    <AppProviders client={client}>
      <SourcesPanel sessionId="sess-src-1" />
    </AppProviders>,
  );
}

const sampleResponse: SourcesResponse = {
  total_count: 3,
  search_runs: [
    {
      id: 'sr-1',
      sub_question_id: 'sq_01',
      provider: 'arxiv',
      query: 'RAG dynamic knowledge',
      round_number: 0,
      status: 'completed',
      result_count: 2,
      error_code: null,
    },
    {
      id: 'sr-2',
      sub_question_id: 'sq_02',
      provider: 'semantic_scholar',
      query: 'RAG grounding metrics',
      round_number: 0,
      status: 'failed',
      result_count: null,
      error_code: 'TIMEOUT',
      error_message: 'Provider timed out after 15s.',
    },
  ],
  sources: [
    {
      id: 'src-full',
      session_id: 'sess-src-1',
      title: 'Full Text RAG Study',
      authors: ['Alice Smith', 'Bob Lee'],
      abstract: 'Abstract text here.',
      publication_date: '2024-02-10',
      venue: 'NeurIPS',
      doi: '10.1234/rag',
      arxiv_id: '2402.00001',
      semantic_scholar_id: null,
      canonical_url: 'https://arxiv.org/abs/2402.00001',
      source_type: 'paper',
      access_status: 'full_text_accessible',
      providers: ['arxiv', 'semantic_scholar'],
      sub_question_ids: ['sq_01'],
      deduplicated_count: 2,
      passage_count: 3,
      created_at: '2026-12-31T14:00:00.000Z',
    },
    {
      id: 'src-abs',
      session_id: 'sess-src-1',
      title: 'Abstract Only Comparison',
      authors: ['Carol Tan'],
      abstract: 'Only abstract available.',
      publication_date: '2023-11-01',
      venue: 'arXiv preprint',
      doi: null,
      arxiv_id: '2311.00002',
      semantic_scholar_id: null,
      canonical_url: 'https://arxiv.org/abs/2311.00002',
      source_type: 'preprint',
      access_status: 'abstract_only',
      providers: ['arxiv'],
      sub_question_ids: ['sq_01'],
      deduplicated_count: 1,
      passage_count: 1,
      created_at: '2026-12-31T14:00:00.000Z',
    },
    {
      id: 'src-meta',
      session_id: 'sess-src-1',
      title: 'Metadata Only Webpage',
      authors: [],
      abstract: null,
      publication_date: null,
      venue: null,
      doi: null,
      arxiv_id: null,
      semantic_scholar_id: null,
      canonical_url: null,
      source_type: 'webpage',
      access_status: 'metadata_only',
      providers: ['web'],
      created_at: '2026-12-31T14:00:00.000Z',
    },
  ],
};

describe('SourcesPanel (Phase 4)', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('renders full-text, abstract-only, metadata-only, and missing metadata without exposing API search runs', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify(sampleResponse), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
      ),
    );

    renderSources();

    expect(await screen.findByText('Full Text RAG Study')).toBeInTheDocument();
    expect(screen.getByText('Abstract Only Comparison')).toBeInTheDocument();
    expect(screen.getByText('Metadata Only Webpage')).toBeInTheDocument();

    expect(screen.getByText('Full text')).toBeInTheDocument();
    expect(screen.getByText('Abstract only')).toBeInTheDocument();
    expect(screen.getByText('Metadata only')).toBeInTheDocument();
    expect(screen.getByText(/not checked against the full paper/i)).toBeInTheDocument();

    // Missing metadata fallbacks
    expect(screen.getByText('Authors unavailable')).toBeInTheDocument();
    expect(screen.getByText('Date unavailable')).toBeInTheDocument();
    expect(screen.getByText('Venue unavailable')).toBeInTheDocument();
    expect(screen.getByText('Source link unavailable')).toBeInTheDocument();

    // API search runs section is hidden so users only see collected resources
    expect(screen.queryByText('Search runs')).not.toBeInTheDocument();
    expect(screen.queryByText(/Partial provider failure/i)).not.toBeInTheDocument();
    expect(screen.queryByText('Provider timed out after 15s.')).not.toBeInTheDocument();
    expect(screen.getByText('Deduplicated (2)')).toBeInTheDocument();
  });

  it('filters sources by access status', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify(sampleResponse), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
      ),
    );

    renderSources();
    await screen.findByText('Full Text RAG Study');

    fireEvent.change(screen.getByLabelText('Filter by access status'), {
      target: { value: 'abstract_only' },
    });

    expect(screen.getByText('Abstract Only Comparison')).toBeInTheDocument();
    expect(screen.queryByText('Full Text RAG Study')).not.toBeInTheDocument();
  });

  it('renders honest empty state when no sources exist', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ sources: [], search_runs: [] }), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
      ),
    );

    renderSources();

    expect(await screen.findByText('No sources collected yet')).toBeInTheDocument();
  });
});
