import { useQuery } from '@tanstack/react-query';
import { BookOpen } from 'lucide-react';
import { useMemo, useState } from 'react';
import { ApiError } from '@/api/client';
import { queryKeys } from '@/api/queryKeys';
import { getSources } from '@/api/sources';
import { EmptyState, ErrorState } from '@/components/feedback';
import { SectionTitle, Skeleton, SkeletonText } from '@/components/ui';
import { GapSearchPanel } from '@/features/gaps';
import { PassageViewerDrawer } from '@/features/passages';
import { SOURCE_ACCESS_STATUSES, type SourceAccessStatus } from '@/types/api';
import type { SourceRecord } from '@/types/source';
import { SearchRunsSummary } from './SearchRunsSummary';
import { SourceCard } from './SourceCard';

type SortOption = 'date_desc' | 'date_asc' | 'title_asc';

export function SourcesPanel({
  sessionId,
  maxGapSearchRounds = 2,
}: {
  sessionId: string;
  maxGapSearchRounds?: number;
}) {
  const [accessFilter, setAccessFilter] = useState<SourceAccessStatus | 'all'>('all');
  const [providerFilter, setProviderFilter] = useState<string>('all');
  const [sortBy, setSortBy] = useState<SortOption>('date_desc');
  const [inspectedSource, setInspectedSource] = useState<SourceRecord | null>(null);

  const sourcesQuery = useQuery({
    queryKey: queryKeys.sessions.sources(sessionId),
    queryFn: ({ signal }) => getSources(sessionId, signal),
    enabled: Boolean(sessionId),
    retry: 1,
  });

  const providers = useMemo(() => {
    const set = new Set<string>();
    for (const source of sourcesQuery.data?.sources ?? []) {
      for (const p of source.providers) {
        set.add(p);
      }
    }
    return Array.from(set).sort();
  }, [sourcesQuery.data?.sources]);

  const filteredSources = useMemo(() => {
    const items = sourcesQuery.data?.sources ?? [];
    const subset = items.filter((source) => {
      if (accessFilter !== 'all' && source.access_status !== accessFilter) return false;
      if (providerFilter !== 'all' && !source.providers.includes(providerFilter)) return false;
      return true;
    });

    return [...subset].sort((a, b) => {
      if (sortBy === 'title_asc') {
        return a.title.localeCompare(b.title);
      }
      const dateA = a.publication_date ? new Date(a.publication_date).getTime() : 0;
      const dateB = b.publication_date ? new Date(b.publication_date).getTime() : 0;
      return sortBy === 'date_asc' ? dateA - dateB : dateB - dateA;
    });
  }, [sourcesQuery.data?.sources, accessFilter, providerFilter, sortBy]);

  if (sourcesQuery.isPending) {
    return (
      <div aria-busy="true" className="space-y-4">
        <Skeleton className="h-24 w-full" />
        <div className="rounded-[6px] border border-border-subtle bg-surface p-5">
          <SkeletonText lines={3} />
        </div>
        <div className="rounded-[6px] border border-border-subtle bg-surface p-5">
          <SkeletonText lines={3} />
        </div>
      </div>
    );
  }

  if (sourcesQuery.isError) {
    const message =
      sourcesQuery.error instanceof ApiError
        ? sourcesQuery.error.userMessage
        : 'Unable to load collected sources.';

    return (
      <ErrorState
        title="Could not load sources"
        message={message}
        onRetry={() => void sourcesQuery.refetch()}
      />
    );
  }

  const {
    sources,
    search_runs: searchRuns = [],
    gap_search_summary: gapSearchSummary,
    total_count: totalCount,
  } = sourcesQuery.data;
  const displayedTotal = typeof totalCount === 'number' ? totalCount : sources.length;

  return (
    <div className="space-y-6">
      <SearchRunsSummary runs={searchRuns} />

      <GapSearchPanel
        summary={gapSearchSummary}
        searchRuns={searchRuns}
        maxGapSearchRounds={maxGapSearchRounds}
      />

      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <SectionTitle>Collected sources</SectionTitle>
          <p className="mt-1 text-xs text-ink-muted tabular-nums">
            Showing {filteredSources.length} of {displayedTotal}{' '}
            {displayedTotal === 1 ? 'source' : 'sources'}
          </p>
        </div>

        {sources.length > 0 && (
          <div className="flex flex-wrap items-center gap-2.5">
            <select
              aria-label="Filter by access status"
              value={accessFilter}
              onChange={(event) =>
                setAccessFilter(event.target.value as SourceAccessStatus | 'all')
              }
              className="min-h-9 rounded-[4px] border border-border-strong bg-surface-muted px-2.5 py-1.5 text-xs text-ink focus-visible:border-accent"
            >
              <option value="all">All access levels</option>
              {SOURCE_ACCESS_STATUSES.map((status) => (
                <option key={status} value={status}>
                  {status.replace(/_/g, ' ')}
                </option>
              ))}
            </select>

            {providers.length > 1 && (
              <select
                aria-label="Filter by provider"
                value={providerFilter}
                onChange={(event) => setProviderFilter(event.target.value)}
                className="min-h-9 rounded-[4px] border border-border-strong bg-surface-muted px-2.5 py-1.5 text-xs text-ink focus-visible:border-accent"
              >
                <option value="all">All providers</option>
                {providers.map((p) => (
                  <option key={p} value={p}>
                    {p}
                  </option>
                ))}
              </select>
            )}

            <select
              aria-label="Sort sources"
              value={sortBy}
              onChange={(event) => setSortBy(event.target.value as SortOption)}
              className="min-h-9 rounded-[4px] border border-border-strong bg-surface-muted px-2.5 py-1.5 text-xs text-ink focus-visible:border-accent"
            >
              <option value="date_desc">Newest first</option>
              <option value="date_asc">Oldest first</option>
              <option value="title_asc">Title A–Z</option>
            </select>
          </div>
        )}
      </div>

      {sources.length === 0 ? (
        <EmptyState
          icon={<BookOpen className="h-5 w-5" />}
          title="No sources collected yet"
          description="Approve the research plan to run configured academic and web searches. Partial provider failures will be shown here if any occur."
        />
      ) : filteredSources.length === 0 ? (
        <EmptyState
          title="No sources match these filters"
          description="Reset the access level or provider filter to view all collected sources."
        />
      ) : (
        <div className="space-y-3.5">
          {filteredSources.map((source) => (
            <SourceCard
              key={source.id}
              source={source}
              onInspectPassages={(record) => setInspectedSource(record)}
            />
          ))}
        </div>
      )}

      <PassageViewerDrawer
        sessionId={sessionId}
        source={inspectedSource}
        open={Boolean(inspectedSource)}
        onClose={() => setInspectedSource(null)}
      />
    </div>
  );
}
