import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import type { SourceRecord } from '@/types/source';
import { PassageViewerDrawer } from './PassageViewerDrawer';

function renderDrawer(node: React.ReactElement) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={client}>{node}</QueryClientProvider>);
}

const fullTextSource: SourceRecord = {
  id: 'src-1',
  session_id: 'sess-1',
  title: 'RAG Full-Text Paper',
  authors: ['Patrick Lewis'],
  abstract: null,
  publication_date: '2020-05-22',
  venue: 'NeurIPS',
  doi: null,
  arxiv_id: '2005.11401',
  semantic_scholar_id: null,
  canonical_url: 'https://arxiv.org/abs/2005.11401',
  source_type: 'paper',
  access_status: 'full_text_accessible',
  providers: ['arxiv'],
  created_at: '2026-12-31T14:00:00.000Z',
  passages: [
    {
      id: 'psg-full',
      source_id: 'src-1',
      text: 'Exact full-text sentence stored verbatim without paraphrasing.',
      passage_type: 'full_text',
      page_number: 4,
      section_title: 'Methods',
      paragraph_index: 2,
      start_offset: 120,
      end_offset: 184,
    },
    {
      id: 'psg-abs',
      source_id: 'src-1',
      text: 'Exact abstract sentence stored verbatim.',
      passage_type: 'abstract',
      page_number: null,
      section_title: null,
      paragraph_index: null,
      start_offset: null,
      end_offset: null,
    },
    {
      id: 'psg-snip',
      source_id: 'src-1',
      text: 'Exact web snippet stored verbatim.',
      passage_type: 'snippet',
      page_number: null,
      section_title: null,
      paragraph_index: null,
      start_offset: null,
      end_offset: null,
    },
  ],
};

describe('PassageViewerDrawer (Phase 5)', () => {
  it('renders full_text, abstract, snippet passages, locators, and missing locator fallback', () => {
    const onClose = vi.fn();
    renderDrawer(<PassageViewerDrawer source={fullTextSource} open onClose={onClose} />);

    expect(screen.getByRole('dialog', { name: 'RAG Full-Text Paper' })).toBeInTheDocument();
    expect(screen.getByText('Full text')).toBeInTheDocument();
    expect(screen.getByText('Full-text passage')).toBeInTheDocument();
    expect(screen.getByText('Abstract passage')).toBeInTheDocument();
    expect(screen.getByText('Snippet')).toBeInTheDocument();

    expect(
      screen.getByText('Exact full-text sentence stored verbatim without paraphrasing.'),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/Page 4 · Methods · Paragraph 2 · Offsets 120–184/),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/Abstract only — full paper text was not inspected/i),
    ).toBeInTheDocument();
    expect(screen.getByText(/surrounding document context may be incomplete/i)).toBeInTheDocument();

    // Missing locator fallback appears for abstract and snippet passages
    expect(screen.getAllByText('Locator unavailable')).toHaveLength(2);

    // Safe external link
    expect(screen.getByRole('link', { name: /Open original source/i })).toHaveAttribute(
      'href',
      'https://arxiv.org/abs/2005.11401',
    );

    // Escape closes drawer
    fireEvent.keyDown(document, { key: 'Escape' });
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it('handles unavailable passages and unavailable source link gracefully', () => {
    const metadataOnlySource: SourceRecord = {
      ...fullTextSource,
      id: 'src-meta',
      canonical_url: null,
      access_status: 'metadata_only',
      passages: [],
    };

    renderDrawer(<PassageViewerDrawer source={metadataOnlySource} open onClose={vi.fn()} />);

    expect(screen.getByText('Passage unavailable')).toBeInTheDocument();
    expect(screen.getByText('Source link unavailable')).toBeInTheDocument();
  });
});
