import { useQuery } from '@tanstack/react-query';
import { Clock, Scale } from 'lucide-react';
import { useMemo, useState } from 'react';
import { getClaimDetail, getClaims } from '@/api/claims';
import { ApiError } from '@/api/client';
import { queryKeys } from '@/api/queryKeys';
import { EmptyState, ErrorState } from '@/components/feedback';
import {
  Badge,
  ClaimStatusBadge,
  Drawer,
  SectionTitle,
  Skeleton,
  SkeletonText,
} from '@/components/ui';
import {
  VerificationBreakdown,
  VerificationSummaryBar,
  type ClaimStatusFilter,
} from '@/features/verification';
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
      {!activeClaim ? null : detailQuery.isPending ? (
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
      ) : (
        <VerificationBreakdown claim={detailQuery.data} />
      )}
    </Drawer>
  );
}

export function ClaimsPanel({ sessionId }: { sessionId: string }) {
  const [selectedClaim, setSelectedClaim] = useState<ClaimRecord | null>(null);
  const [statusFilter, setStatusFilter] = useState<ClaimStatusFilter>('all');

  const claimsQuery = useQuery({
    queryKey: queryKeys.sessions.claims(sessionId),
    queryFn: ({ signal }) => getClaims(sessionId, signal),
    enabled: Boolean(sessionId),
  });

  const filteredClaims = useMemo(() => {
    const items = claimsQuery.data?.claims ?? [];
    if (statusFilter === 'all') return items;
    if (statusFilter === 'awaiting_verification') {
      return items.filter((claim) => claim.verified === false);
    }
    return items.filter(
      (claim) => claim.verified !== false && claim.aggregate_status === statusFilter,
    );
  }, [claimsQuery.data?.claims, statusFilter]);

  const groups = useMemo<ClaimGroup[]>(() => {
    const map = new Map<string, ClaimGroup>();

    for (const claim of filteredClaims) {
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
  }, [filteredClaims]);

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
            Showing {filteredClaims.length} of {displayedTotal}{' '}
            {displayedTotal === 1 ? 'claim' : 'claims'} across {groups.length}{' '}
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

      {claims.length > 0 && (
        <VerificationSummaryBar
          claims={claims}
          activeFilter={statusFilter}
          onFilterChange={setStatusFilter}
        />
      )}

      {claims.length === 0 ? (
        <EmptyState
          icon={<Scale className="h-5 w-5" />}
          title="No claims extracted yet"
          description="Once sources are retrieved and passages extracted, distinct factual claims will appear here grouped by sub-question."
        />
      ) : filteredClaims.length === 0 ? (
        <EmptyState
          title="No claims match this status filter"
          description="Select All in the verification summary bar to view all claims, including disputed and unsupported items."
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
