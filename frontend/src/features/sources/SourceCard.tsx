import { ExternalLink, FileText, Layers } from 'lucide-react';
import { AccessStatusBadge, Badge, Button } from '@/components/ui';
import { getSafeExternalUrl } from '@/lib/url';
import type { SourceRecord } from '@/types/source';

function formatPublicationDate(dateStr: string | null): string {
  if (!dateStr) return 'Date unavailable';
  const parsed = new Date(dateStr);
  if (Number.isNaN(parsed.getTime())) return 'Date unavailable';
  return parsed.toLocaleDateString(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  });
}

function formatSourceType(type: SourceRecord['source_type']): string {
  return type.replace(/_/g, ' ');
}

export function SourceCard({
  source,
  onInspectPassages,
}: {
  source: SourceRecord;
  onInspectPassages?: (source: SourceRecord) => void;
}) {
  const safeUrl = getSafeExternalUrl(source.canonical_url);
  const authorText = source.authors.length > 0 ? source.authors.join(', ') : 'Authors unavailable';

  return (
    <article className="veritas-card-surface rounded-[6px] border border-border-subtle bg-surface/88 p-5 backdrop-blur-sm transition-colors duration-150 hover:border-border-strong">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 flex-1 space-y-1.5">
          <h3 className="font-serif text-[1.08rem] font-medium leading-snug text-ink">
            {safeUrl ? (
              <a
                href={safeUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-baseline gap-1.5 text-ink no-underline hover:underline"
              >
                <span>{source.title}</span>
                <ExternalLink className="h-3.5 w-3.5 shrink-0 text-ink-muted" aria-hidden="true" />
              </a>
            ) : (
              source.title
            )}
          </h3>

          <p className="text-xs leading-relaxed text-ink-secondary">{authorText}</p>
        </div>

        <AccessStatusBadge status={source.access_status} />
      </div>

      <dl className="mt-3.5 flex flex-wrap items-center gap-x-4 gap-y-1.5 text-xs text-ink-muted">
        <div className="inline-flex items-center gap-1">
          <dt className="sr-only">Publication date</dt>
          <dd className="tabular-nums">{formatPublicationDate(source.publication_date)}</dd>
        </div>

        <div className="inline-flex items-center gap-1">
          <dt className="sr-only">Venue</dt>
          <dd>{source.venue || 'Venue unavailable'}</dd>
        </div>

        <div className="inline-flex items-center gap-1">
          <dt className="sr-only">Source type</dt>
          <dd className="capitalize">{formatSourceType(source.source_type)}</dd>
        </div>

        {source.doi && (
          <div className="inline-flex items-center gap-1 font-mono text-[11px]">
            <dt className="text-ink-muted">DOI:</dt>
            <dd className="text-ink-secondary">{source.doi}</dd>
          </div>
        )}

        {source.arxiv_id && (
          <div className="inline-flex items-center gap-1 font-mono text-[11px]">
            <dt className="text-ink-muted">arXiv:</dt>
            <dd className="text-ink-secondary">{source.arxiv_id}</dd>
          </div>
        )}
      </dl>

      {source.access_status === 'abstract_only' && (
        <p className="mt-3 text-xs text-disputed">
          Only the abstract was accessible — claims from this source were not checked against the
          full paper.
        </p>
      )}

      <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-white/[0.07] pt-3">
        <div className="flex flex-wrap items-center gap-1.5">
          {source.providers.map((provider) => (
            <Badge key={provider} tone="neutral">
              <span className="font-mono text-[11px]">{provider}</span>
            </Badge>
          ))}

          {typeof source.deduplicated_count === 'number' && source.deduplicated_count > 1 && (
            <Badge
              tone="review"
              icon={<Layers className="h-3 w-3" />}
              title={`Merged from ${source.deduplicated_count} provider records`}
            >
              Deduplicated ({source.deduplicated_count})
            </Badge>
          )}

          {source.sub_question_ids?.map((sqId) => (
            <span
              key={sqId}
              className="rounded-[3px] border border-white/10 bg-white/[0.04] px-1.5 py-0.5 font-mono text-[11px] text-ink-muted"
            >
              {sqId}
            </span>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-3 text-xs">
          {typeof source.passage_count === 'number' && (
            <span className="font-mono text-ink-muted tabular-nums">
              {source.passage_count} {source.passage_count === 1 ? 'passage' : 'passages'}
            </span>
          )}
          {onInspectPassages && (
            <Button
              variant="ghost"
              size="sm"
              onClick={() => onInspectPassages(source)}
              leftIcon={<FileText className="h-3.5 w-3.5" />}
            >
              Inspect passages
            </Button>
          )}
          {safeUrl ? (
            <a
              href={safeUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 font-medium text-ink-secondary no-underline hover:text-ink"
            >
              <span>Open source</span>
              <ExternalLink className="h-3 w-3" aria-hidden="true" />
            </a>
          ) : (
            <span className="text-ink-muted">Source link unavailable</span>
          )}
        </div>
      </div>
    </article>
  );
}
