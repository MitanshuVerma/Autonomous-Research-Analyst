import { useQuery } from '@tanstack/react-query';
import { BookOpen, ExternalLink, FileText, Info } from 'lucide-react';
import { useCallback, useMemo, useState } from 'react';
import { ApiError } from '@/api/client';
import { queryKeys } from '@/api/queryKeys';
import { getReport } from '@/api/reports';
import { EmptyState, ErrorState } from '@/components/feedback';
import { AccessStatusBadge, Badge, Skeleton, SkeletonText } from '@/components/ui';
import { EvidenceInspectorDrawer } from '@/features/evidence-inspector';
import { ExportMarkdownButton, ExportPdfButton, FollowUpPanel } from '@/features/follow-up';
import { getSafeExternalUrl } from '@/lib/url';
import type { AggregateClaimStatus } from '@/types/api';
import type { ClaimDetailResponse } from '@/types/claim';
import type { ReportReference, ReportSection, ReportSectionKind } from '@/types/report';
import { ReportBlockButton } from './ReportBlockButton';
import { ReportEditorBar } from './ReportEditorBar';

const SECTION_ORDER: ReportSectionKind[] = [
  'executive_summary',
  'scope_method',
  'findings',
  'agreements_disagreements',
  'gaps_limitations',
  'conclusion',
];

function sortSections(sections: ReportSection[]): ReportSection[] {
  return [...sections].sort((a, b) => {
    const idxA = SECTION_ORDER.indexOf(a.kind);
    const idxB = SECTION_ORDER.indexOf(b.kind);
    return (idxA === -1 ? 99 : idxA) - (idxB === -1 ? 99 : idxB);
  });
}

function formatDateTime(iso: string): string {
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) return iso;
  return parsed.toLocaleString(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

/**
 * Renders the structured research report with stable claim-ID interactivity.
 * Clicking any factual claim block opens EvidenceInspectorDrawer via `/api/v1/claims/{claim_id}`
 * and keeps the selected claim highlighted while the inspector is open.
 */
export function ReportPanel({ sessionId }: { sessionId: string }) {
  const [selectedClaimId, setSelectedClaimId] = useState<string | null>(null);
  const [syncedStatuses, setSyncedStatuses] = useState<Record<string, AggregateClaimStatus>>({});

  const reportQuery = useQuery({
    queryKey: queryKeys.sessions.report(sessionId),
    queryFn: ({ signal }) => getReport(sessionId, signal),
    enabled: Boolean(sessionId),
    retry: (failureCount, error) => {
      if (error instanceof ApiError && error.status === 404) return false;
      return failureCount < 1;
    },
  });

  const handleClaimLoaded = useCallback((claim: ClaimDetailResponse) => {
    setSyncedStatuses((prev) => {
      if (prev[claim.id] === claim.aggregate_status) return prev;
      return { ...prev, [claim.id]: claim.aggregate_status };
    });
  }, []);

  const referencesById = useMemo(() => {
    const map = new Map<string, ReportReference>();
    for (const ref of reportQuery.data?.references ?? []) {
      map.set(ref.source_id, ref);
    }
    return map;
  }, [reportQuery.data?.references]);

  const orderedSections = useMemo(
    () => sortSections(reportQuery.data?.sections ?? []),
    [reportQuery.data?.sections],
  );

  if (reportQuery.isPending) {
    return (
      <div aria-busy="true" className="space-y-5">
        <Skeleton className="h-8 w-2/3" />
        <Skeleton className="h-4 w-48" />
        <div className="rounded-[6px] border border-border-subtle bg-surface p-6">
          <SkeletonText lines={5} />
        </div>
        <div className="rounded-[6px] border border-border-subtle bg-surface p-6">
          <SkeletonText lines={4} />
        </div>
      </div>
    );
  }

  if (reportQuery.isError) {
    if (reportQuery.error instanceof ApiError && reportQuery.error.status === 404) {
      return (
        <EmptyState
          icon={<FileText className="h-5 w-5" />}
          title="No report generated yet"
          description="The structured report appears here once source collection, claim extraction, verification, and any bounded gap searches complete."
        />
      );
    }

    const message =
      reportQuery.error instanceof ApiError
        ? reportQuery.error.userMessage
        : 'Unable to load the research report.';

    return (
      <ErrorState
        title="Could not load report"
        message={message}
        onRetry={() => void reportQuery.refetch()}
      />
    );
  }

  const report = reportQuery.data;
  const hasStructuredSections = orderedSections.length > 0;

  return (
    <div className="space-y-8">
      <article className="space-y-8">
        <header className="space-y-3 border-b border-white/[0.1] pb-6">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <h2 className="font-serif text-[1.65rem] font-normal leading-[1.2] tracking-[-0.02em] text-ink sm:text-[1.9rem]">
              {report.title}
            </h2>
            <div className="flex flex-wrap items-start gap-2.5">
              <ExportMarkdownButton sessionId={sessionId} />
              <ExportPdfButton sessionId={sessionId} />
            </div>
          </div>
          <p className="text-sm leading-relaxed text-ink-secondary">{report.research_question}</p>

          <div className="flex flex-wrap items-center gap-x-4 gap-y-2 pt-1 text-xs text-ink-muted">
            <span className="tabular-nums">Generated {formatDateTime(report.generated_at)}</span>
            {typeof report.version === 'number' && (
              <span className="font-mono tabular-nums">v{report.version}</span>
            )}
            {report.model_name && <span className="font-mono">{report.model_name}</span>}
            {report.prompt_version && (
              <span className="font-mono">prompt: {report.prompt_version}</span>
            )}
          </div>

          <p className="flex items-start gap-2 rounded-[4px] border border-white/[0.08] bg-white/[0.03] px-3 py-2 text-xs text-ink-secondary">
            <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-ink-muted" aria-hidden="true" />
            <span>
              Select any outlined factual claim block to open its exact stored passages and
              verification rationale using its stable <code className="font-mono">claim_id</code>.
            </span>
          </p>
        </header>

        <ReportEditorBar sessionId={sessionId} />

        {hasStructuredSections ? (
          <div className="space-y-8">
            {orderedSections.map((section) => (
              <section
                key={section.id}
                aria-labelledby={`report-sec-${section.id}`}
                className="space-y-3.5"
              >
                <h3
                  id={`report-sec-${section.id}`}
                  className="font-serif text-[1.25rem] font-normal tracking-[-0.01em] text-ink"
                >
                  {section.title}
                </h3>

                <div className="space-y-3">
                  {section.blocks.map((block) =>
                    block.block_type === 'claim' && block.claim_id ? (
                      <ReportBlockButton
                        key={block.id}
                        block={block}
                        resolvedStatus={syncedStatuses[block.claim_id]}
                        referencesById={referencesById}
                        isSelected={selectedClaimId === block.claim_id}
                        onSelect={(claimId) => setSelectedClaimId(claimId)}
                      />
                    ) : (
                      <p
                        key={block.id}
                        className="font-serif text-[0.98rem] leading-[1.7] whitespace-pre-wrap text-ink-secondary"
                      >
                        {block.text}
                      </p>
                    ),
                  )}
                </div>
              </section>
            ))}
          </div>
        ) : report.markdown_fallback ? (
          <section aria-labelledby="report-markdown-fallback" className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 id="report-markdown-fallback" className="font-serif text-lg font-medium text-ink">
                Report text (Markdown fallback)
              </h3>
              <Badge tone="review">Unstructured fallback</Badge>
            </div>
            <p className="text-xs text-ink-muted">
              Structured claim blocks were not returned for this report, so interactive claim
              linking is unavailable.
            </p>
            <pre className="overflow-x-auto rounded-[6px] border border-border-subtle bg-paper/75 p-5 font-mono text-xs leading-relaxed whitespace-pre-wrap text-ink-secondary">
              {report.markdown_fallback}
            </pre>
          </section>
        ) : (
          <EmptyState
            icon={<FileText className="h-5 w-5" />}
            title="Report content is empty"
            description="No structured report sections or Markdown fallback were returned by the backend."
          />
        )}

        <section
          aria-labelledby="report-references-heading"
          className="space-y-4 border-t border-white/[0.1] pt-6"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3
              id="report-references-heading"
              className="flex items-center gap-2 font-serif text-[1.2rem] font-normal text-ink"
            >
              <BookOpen className="h-4 w-4 text-ink-muted" aria-hidden="true" />
              <span>References</span>
            </h3>
            <span className="font-mono text-xs text-ink-muted tabular-nums">
              {report.references.length} {report.references.length === 1 ? 'source' : 'sources'}
            </span>
          </div>

          {report.references.length === 0 ? (
            <p className="text-xs text-ink-muted">No references recorded in this report.</p>
          ) : (
            <ol className="space-y-3">
              {report.references.map((ref) => {
                const safeUrl = getSafeExternalUrl(ref.canonical_url ?? null);

                return (
                  <li
                    key={ref.source_id}
                    className="rounded-[6px] border border-border-subtle bg-surface/70 p-4"
                  >
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div className="min-w-0 flex-1 space-y-1">
                        <div className="flex flex-wrap items-center gap-2">
                          {ref.citation_key && (
                            <span className="rounded-[3px] border border-white/10 bg-white/[0.04] px-1.5 py-0.5 font-mono text-[11px] text-ink-secondary">
                              {ref.citation_key}
                            </span>
                          )}
                          <h4 className="font-serif text-[0.98rem] font-medium leading-snug text-ink">
                            {safeUrl ? (
                              <a
                                href={safeUrl}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="inline-flex items-baseline gap-1.5 text-ink no-underline hover:underline"
                              >
                                <span>{ref.title}</span>
                                <ExternalLink
                                  className="h-3 w-3 shrink-0 text-ink-muted"
                                  aria-hidden="true"
                                />
                              </a>
                            ) : (
                              ref.title
                            )}
                          </h4>
                        </div>
                        <p className="text-xs text-ink-muted">
                          {ref.authors && ref.authors.length > 0
                            ? ref.authors.join(', ')
                            : 'Authors unavailable'}
                          {ref.venue ? ` · ${ref.venue}` : ''}
                          {ref.publication_date ? ` · ${ref.publication_date}` : ''}
                        </p>
                      </div>

                      <AccessStatusBadge status={ref.access_status} />
                    </div>

                    {ref.access_status === 'abstract_only' && (
                      <p className="mt-2 text-xs text-disputed">
                        Abstract only — full paper text was not checked.
                      </p>
                    )}

                    {!safeUrl && (
                      <p className="mt-2 text-xs text-ink-muted">Source link unavailable</p>
                    )}
                  </li>
                );
              })}
            </ol>
          )}
        </section>
      </article>

      <FollowUpPanel
        sessionId={sessionId}
        onInspectClaim={(claimId) => setSelectedClaimId(claimId)}
      />

      <EvidenceInspectorDrawer
        claimId={selectedClaimId}
        open={Boolean(selectedClaimId)}
        onClose={() => setSelectedClaimId(null)}
        onClaimLoaded={handleClaimLoaded}
      />
    </div>
  );
}
