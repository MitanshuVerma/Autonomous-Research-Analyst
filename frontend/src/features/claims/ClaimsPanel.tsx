import { useQuery } from '@tanstack/react-query';
import { Clock, ExternalLink, FileText, Scale } from 'lucide-react';
import { useMemo, useState } from 'react';
import { getClaimDetail, getClaims } from '@/api/claims';
import { ApiError } from '@/api/client';
import { queryKeys } from '@/api/queryKeys';
import { EmptyState, ErrorState } from '@/components/feedback';
import {
  AccessStatusBadge,
  Badge,
  ClaimStatusBadge,
  Drawer,
  EvidenceRelationBadge,
  SectionTitle,
  Skeleton,
  SkeletonText,
} from '@/components/ui';
import { PassageCard } from '@/features/passages';
import { getSafeExternalUrl } from '@/lib/url';
import type { ClaimRecord } from '@/types/claim';
import { ClaimCard } from './ClaimCard';

interface ClaimGroup {
  key: string;
  subQuestionId: string | null;
  heading: string;
  claims: ClaimRecord[];
}

function ClaimPassagesDrawer({
  claim,
  open,
  onClose,
}: {
  claim: ClaimRecord | null;
  open: boolean;
  onClose: () => void;
}) {
  const claimId = claim?.id ?? '';

  const detailQuery = useQuery({
    queryKey: queryKeys.claims.detail(claimId),
    queryFn: ({ signal }) => getClaimDetail(claimId, signal),
    enabled: open && Boolean(claimId),
  });

  const activeClaim = detailQuery.data ?? claim;
  const isPendingVerification = activeClaim?.verified === false;

  return (
    <Drawer
      open={open}
      onClose={onClose}
      title="Claim passages"
      subtitle={
        activeClaim ? (
          <div className="flex flex-wrap items-center gap-2">
            {isPendingVerification ? (
              <Badge
                tone="review"
                icon={<Clock className="h-3.5 w-3.5" />}
                title="This claim has not yet completed verification."
              >
                Awaiting verification
              </Badge>
            ) : (
              <ClaimStatusBadge status={activeClaim.aggregate_status} />
            )}
            <span className="font-mono text-[11px] text-ink-muted">{activeClaim.id}</span>
          </div>
        ) : undefined
      }
    >
      {!activeClaim ? null : (
        <div className="space-y-5">
          <div className="rounded-[6px] border border-white/[0.1] bg-paper/70 p-4">
            <p className="text-[11px] font-medium text-ink-muted">Claim statement</p>
            <p className="mt-1.5 font-serif text-[0.98rem] leading-[1.6] break-words whitespace-pre-wrap text-ink">
              {activeClaim.claim_text}
            </p>
          </div>

          {detailQuery.isPending ? (
            <div aria-busy="true" className="space-y-4">
              <div className="rounded-[6px] border border-border-subtle bg-surface p-4">
                <Skeleton className="h-4 w-48" />
                <SkeletonText lines={3} className="mt-3" />
              </div>
              <div className="rounded-[6px] border border-border-subtle bg-surface p-4">
                <Skeleton className="h-4 w-40" />
                <SkeletonText lines={3} className="mt-3" />
              </div>
            </div>
          ) : detailQuery.isError ? (
            <ErrorState
              title="Could not load claim passages"
              message={
                detailQuery.error instanceof ApiError
                  ? detailQuery.error.userMessage
                  : 'Unable to load linked passages for this claim.'
              }
              onRetry={() => void detailQuery.refetch()}
            />
          ) : detailQuery.data.evidence.length === 0 ? (
            <EmptyState
              icon={<FileText className="h-5 w-5" />}
              title="No linked passages yet"
              description={
                isPendingVerification
                  ? 'This claim is awaiting verification against extracted source passages.'
                  : 'No stored source passages are linked to this claim.'
              }
            />
          ) : (
            <div className="space-y-5">
              {detailQuery.data.evidence.map((item) => {
                const safeUrl = getSafeExternalUrl(item.source?.canonical_url ?? null);

                return (
                  <section
                    key={item.id}
                    className="space-y-3 rounded-[6px] border border-border-subtle bg-surface/65 p-4"
                  >
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div className="min-w-0 flex-1 space-y-1">
                        {item.source ? (
                          <>
                            <h3 className="font-serif text-[0.98rem] font-medium leading-snug text-ink">
                              {safeUrl ? (
                                <a
                                  href={safeUrl}
                                  target="_blank"
                                  rel="noopener noreferrer"
                                  className="inline-flex items-baseline gap-1.5 text-ink no-underline hover:underline"
                                >
                                  <span>{item.source.title}</span>
                                  <ExternalLink
                                    className="h-3 w-3 shrink-0 text-ink-muted"
                                    aria-hidden="true"
                                  />
                                </a>
                              ) : (
                                item.source.title
                              )}
                            </h3>
                            <p className="text-xs text-ink-muted">
                              {item.source.authors && item.source.authors.length > 0
                                ? item.source.authors.join(', ')
                                : 'Authors unavailable'}
                              {item.source.venue ? ` · ${item.source.venue}` : ''}
                              {item.source.publication_date
                                ? ` · ${item.source.publication_date}`
                                : ''}
                            </p>
                          </>
                        ) : (
                          <p className="font-mono text-xs text-ink-muted">
                            Source ID: {item.source_id}
                          </p>
                        )}
                      </div>

                      <div className="flex flex-wrap items-center gap-1.5">
                        {!isPendingVerification && (
                          <EvidenceRelationBadge relation={item.relation} />
                        )}
                        {item.source && <AccessStatusBadge status={item.source.access_status} />}
                      </div>
                    </div>

                    {item.passage ? (
                      <PassageCard
                        passage={item.passage}
                        highlightedSpan={item.span_validated ? item.evidence_span : null}
                      />
                    ) : (
                      <div className="rounded-[4px] border border-white/[0.08] bg-paper/50 p-3 text-xs text-ink-muted">
                        Passage text unavailable ({item.passage_id}).
                      </div>
                    )}

                    {item.rationale && (
                      <p className="text-xs leading-relaxed text-ink-secondary">
                        <span className="font-medium text-ink">Verification note: </span>
                        {item.rationale}
                      </p>
                    )}
                  </section>
                );
              })}
            </div>
          )}
        </div>
      )}
    </Drawer>
  );
}

export function ClaimsPanel({ sessionId }: { sessionId: string }) {
  const [selectedClaim, setSelectedClaim] = useState<ClaimRecord | null>(null);

  const claimsQuery = useQuery({
    queryKey: queryKeys.sessions.claims(sessionId),
    queryFn: ({ signal }) => getClaims(sessionId, signal),
    enabled: Boolean(sessionId),
  });

  const groups = useMemo<ClaimGroup[]>(() => {
    const items = claimsQuery.data?.claims ?? [];
    const map = new Map<string, ClaimGroup>();

    for (const claim of items) {
      const key = claim.sub_question_id ?? '__unassigned__';
      const existing = map.get(key);
      if (existing) {
        existing.claims.push(claim);
        if (!existing.heading && claim.sub_question_text) {
          existing.heading = claim.sub_question_text;
        }
      } else {
        map.set(key, {
          key,
          subQuestionId: claim.sub_question_id,
          heading:
            claim.sub_question_id === null
              ? 'Unassigned claims'
              : (claim.sub_question_text ?? claim.sub_question_id),
          claims: [claim],
        });
      }
    }

    return Array.from(map.values());
  }, [claimsQuery.data?.claims]);

  if (claimsQuery.isPending) {
    return (
      <div aria-busy="true" className="space-y-4">
        <Skeleton className="h-6 w-48" />
        <div className="rounded-[6px] border border-border-subtle bg-surface p-5">
          <SkeletonText lines={3} />
        </div>
        <div className="rounded-[6px] border border-border-subtle bg-surface p-5">
          <SkeletonText lines={3} />
        </div>
      </div>
    );
  }

  if (claimsQuery.isError) {
    const message =
      claimsQuery.error instanceof ApiError
        ? claimsQuery.error.userMessage
        : 'Unable to load extracted claims.';

    return (
      <ErrorState
        title="Could not load claims"
        message={message}
        onRetry={() => void claimsQuery.refetch()}
      />
    );
  }

  const { claims, total_count: totalCount } = claimsQuery.data;
  const displayedTotal = typeof totalCount === 'number' ? totalCount : claims.length;
  const pendingCount = claims.filter((c) => c.verified === false).length;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <SectionTitle>Extracted claims</SectionTitle>
          <p className="mt-1 text-xs text-ink-muted tabular-nums">
            {displayedTotal} {displayedTotal === 1 ? 'claim' : 'claims'} across {groups.length}{' '}
            {groups.length === 1 ? 'group' : 'groups'}
          </p>
        </div>

        {pendingCount > 0 && (
          <Badge
            tone="review"
            icon={<Clock className="h-3.5 w-3.5" />}
            title="Some extracted claims have not yet been verified against source passages."
          >
            {pendingCount} awaiting verification
          </Badge>
        )}
      </div>

      {claims.length === 0 ? (
        <EmptyState
          icon={<Scale className="h-5 w-5" />}
          title="No claims extracted yet"
          description="Once sources are retrieved and passages extracted, distinct factual claims will appear here grouped by sub-question."
        />
      ) : (
        <div className="space-y-8">
          {groups.map((group) => (
            <section key={group.key} className="space-y-3.5">
              <div className="flex flex-wrap items-baseline justify-between gap-2 border-b border-white/[0.08] pb-2">
                <div className="flex min-w-0 flex-wrap items-baseline gap-2.5">
                  {group.subQuestionId && (
                    <span className="rounded-[3px] border border-white/10 bg-white/[0.04] px-1.5 py-0.5 font-mono text-[11px] text-ink-muted">
                      {group.subQuestionId}
                    </span>
                  )}
                  <h3 className="font-serif text-[1.02rem] font-medium leading-snug text-ink">
                    {group.heading}
                  </h3>
                </div>
                <span className="shrink-0 font-mono text-xs text-ink-muted tabular-nums">
                  {group.claims.length} {group.claims.length === 1 ? 'claim' : 'claims'}
                </span>
              </div>

              <div className="space-y-3.5">
                {group.claims.map((claim) => (
                  <ClaimCard
                    key={claim.id}
                    claim={claim}
                    onInspectPassages={(record) => setSelectedClaim(record)}
                  />
                ))}
              </div>
            </section>
          ))}
        </div>
      )}

      <ClaimPassagesDrawer
        claim={selectedClaim}
        open={Boolean(selectedClaim)}
        onClose={() => setSelectedClaim(null)}
      />
    </div>
  );
}
