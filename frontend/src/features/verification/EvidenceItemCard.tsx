import { AlertTriangle, ExternalLink, Quote } from 'lucide-react';
import { AccessStatusBadge, Badge, EvidenceRelationBadge } from '@/components/ui';
import { PassageCard } from '@/features/passages';
import { getSafeExternalUrl } from '@/lib/url';
import type { ClaimEvidenceItem } from '@/types/claim';

function hasValidatedSpan(item: ClaimEvidenceItem): boolean {
  if (!item.span_validated) return false;
  const span = item.evidence_span?.trim();
  if (!span || !item.passage?.text) return false;
  return item.passage.text.includes(span);
}

/**
 * Displays one verified claim-to-passage evidence item.
 * Excerpt spans are rendered in quotation styling ONLY when the backend confirms
 * span_validated === true AND the span matches the stored verbatim passage text.
 */
export function EvidenceItemCard({
  item,
  showRelation = true,
}: {
  item: ClaimEvidenceItem;
  showRelation?: boolean;
}) {
  const safeUrl = getSafeExternalUrl(item.source?.canonical_url ?? null);
  const spanIsValidated = hasValidatedSpan(item);
  const hasUnvalidatedSpan = Boolean(item.evidence_span?.trim()) && !spanIsValidated;
  const isAbstractOnly =
    item.source?.access_status === 'abstract_only' || item.passage?.passage_type === 'abstract';

  return (
    <article className="space-y-3 rounded-[6px] border border-border-subtle bg-surface/75 p-4">
      <div className="flex flex-wrap items-start justify-between gap-2.5">
        <div className="min-w-0 flex-1 space-y-1">
          {item.source ? (
            <>
              <h4 className="font-serif text-[0.98rem] font-medium leading-snug text-ink">
                {safeUrl ? (
                  <a
                    href={safeUrl}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-baseline gap-1.5 text-ink no-underline hover:underline"
                  >
                    <span>{item.source.title}</span>
                    <ExternalLink className="h-3 w-3 shrink-0 text-ink-muted" aria-hidden="true" />
                  </a>
                ) : (
                  item.source.title
                )}
              </h4>
              <p className="text-xs text-ink-muted">
                {item.source.authors && item.source.authors.length > 0
                  ? item.source.authors.join(', ')
                  : 'Authors unavailable'}
                {item.source.venue ? ` · ${item.source.venue}` : ''}
                {item.source.publication_date ? ` · ${item.source.publication_date}` : ''}
              </p>
              {item.source.providers && item.source.providers.length > 0 && (
                <div className="flex flex-wrap items-center gap-1.5 pt-0.5">
                  {item.source.providers.map((provider) => (
                    <Badge key={provider} tone="neutral">
                      <span className="font-mono text-[10px]">{provider}</span>
                    </Badge>
                  ))}
                </div>
              )}
            </>
          ) : (
            <p className="font-mono text-xs text-ink-muted">Source ID: {item.source_id}</p>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          {showRelation && <EvidenceRelationBadge relation={item.relation} />}
          {item.source && <AccessStatusBadge status={item.source.access_status} />}
        </div>
      </div>

      {isAbstractOnly && (
        <p className="flex items-start gap-2 rounded-[4px] border border-disputed-border bg-disputed-bg px-3 py-2 text-xs text-disputed">
          <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span>Abstract only — the full paper was not checked for this source.</span>
        </p>
      )}

      {spanIsValidated && item.evidence_span && (
        <div className="rounded-[4px] border border-supported-border bg-supported-bg/45 px-3.5 py-2.5">
          <p className="flex items-center gap-1.5 text-[11px] font-medium text-supported">
            <Quote className="h-3 w-3 shrink-0" aria-hidden="true" />
            <span>Validated excerpt (matches stored passage)</span>
          </p>
          <blockquote className="mt-1.5 border-l-2 border-supported/50 pl-3 font-serif text-[0.92rem] leading-relaxed text-ink">
            {item.evidence_span}
          </blockquote>
        </div>
      )}

      {hasUnvalidatedSpan && (
        <p className="flex items-start gap-2 rounded-[4px] border border-review-border bg-review-bg/60 px-3 py-2 text-xs text-review">
          <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span>
            Candidate excerpt was not validated against the stored passage text and is not quoted.
          </span>
        </p>
      )}

      {item.passage ? (
        <PassageCard
          passage={item.passage}
          highlightedSpan={spanIsValidated ? item.evidence_span : null}
        />
      ) : (
        <div className="rounded-[4px] border border-white/[0.08] bg-paper/50 p-3 text-xs text-ink-muted">
          Passage text unavailable ({item.passage_id}).
        </div>
      )}

      {item.rationale && (
        <p className="text-xs leading-relaxed text-ink-secondary">
          <span className="font-medium text-ink">Verifier rationale: </span>
          {item.rationale}
        </p>
      )}

      {(item.model_name || item.prompt_version) && (
        <p className="font-mono text-[11px] text-ink-muted">
          {item.model_name ? `model: ${item.model_name}` : ''}
          {item.model_name && item.prompt_version ? ' · ' : ''}
          {item.prompt_version ? `prompt: ${item.prompt_version}` : ''}
        </p>
      )}
    </article>
  );
}
