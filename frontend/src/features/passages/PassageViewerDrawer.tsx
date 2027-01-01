import { useQuery } from '@tanstack/react-query';
import { ExternalLink, FileX2 } from 'lucide-react';
import { ApiError } from '@/api/client';
import { getSourcePassages } from '@/api/sources';
import { EmptyState, ErrorState } from '@/components/feedback';
import { AccessStatusBadge, Drawer, SkeletonText } from '@/components/ui';
import { getSafeExternalUrl } from '@/lib/url';
import type { SourceRecord } from '@/types/source';
import { PassageCard } from './PassageCard';

export function PassageViewerDrawer({
  sessionId,
  source,
  open,
  onClose,
}: {
  sessionId?: string;
  source: SourceRecord | null;
  open: boolean;
  onClose: () => void;
}) {
  const hasEmbeddedPassages = Array.isArray(source?.passages);
  const shouldFetch = Boolean(open && source && sessionId && !hasEmbeddedPassages);

  const passagesQuery = useQuery({
    queryKey: ['sessions', sessionId ?? '', 'sources', source?.id ?? '', 'passages'],
    queryFn: ({ signal }) => getSourcePassages(sessionId!, source!.id, signal),
    enabled: shouldFetch,
  });

  if (!source) {
    return (
      <Drawer open={open} onClose={onClose} title="Passages">
        <EmptyState
          icon={<FileX2 className="h-5 w-5" />}
          title="Passage unavailable"
          description="Select a source to inspect its stored passages."
        />
      </Drawer>
    );
  }

  const safeUrl = getSafeExternalUrl(source.canonical_url);
  const passages = hasEmbeddedPassages ? (source.passages ?? []) : (passagesQuery.data ?? []);

  return (
    <Drawer
      open={open}
      onClose={onClose}
      title={source.title}
      subtitle={
        <div className="flex flex-wrap items-center gap-2 pt-1">
          <AccessStatusBadge status={source.access_status} />
          {source.venue && <span>{source.venue}</span>}
          {source.publication_date && (
            <span className="tabular-nums">· {source.publication_date}</span>
          )}
        </div>
      }
      footer={
        <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
          <span className="font-mono text-ink-muted tabular-nums">
            {passages.length} {passages.length === 1 ? 'passage' : 'passages'} stored
          </span>
          {safeUrl ? (
            <a
              href={safeUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1.5 font-medium text-ink no-underline hover:underline"
            >
              <span>Open original source</span>
              <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
            </a>
          ) : (
            <span className="text-ink-muted">Source link unavailable</span>
          )}
        </div>
      }
    >
      <div className="space-y-4">
        {shouldFetch && passagesQuery.isPending ? (
          <div
            aria-busy="true"
            className="rounded-[6px] border border-border-subtle bg-surface p-5"
          >
            <SkeletonText lines={4} />
          </div>
        ) : shouldFetch && passagesQuery.isError ? (
          <ErrorState
            title="Could not load passages"
            message={
              passagesQuery.error instanceof ApiError
                ? passagesQuery.error.userMessage
                : 'Unable to load stored passages for this source.'
            }
            onRetry={() => void passagesQuery.refetch()}
          />
        ) : passages.length === 0 ? (
          <EmptyState
            icon={<FileX2 className="h-5 w-5" />}
            title="Passage unavailable"
            description={
              source.access_status === 'metadata_only' || source.access_status === 'inaccessible'
                ? 'Only bibliographic metadata was accessible, so no verbatim passage was stored.'
                : 'No extracted passages were returned for this source.'
            }
          />
        ) : (
          passages.map((passage) => <PassageCard key={passage.id} passage={passage} />)
        )}
      </div>
    </Drawer>
  );
}
