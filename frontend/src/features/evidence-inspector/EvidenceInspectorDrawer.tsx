import { useQuery } from '@tanstack/react-query';
import { useEffect } from 'react';
import { getClaimDetail } from '@/api/claims';
import { ApiError } from '@/api/client';
import { queryKeys } from '@/api/queryKeys';
import { ErrorState } from '@/components/feedback';
import { ClaimStatusBadge, Drawer, Skeleton, SkeletonText } from '@/components/ui';
import { VerificationBreakdown } from '@/features/verification';
import type { ClaimDetailResponse } from '@/types/claim';

export interface EvidenceInspectorDrawerProps {
  claimId: string | null;
  open: boolean;
  onClose: () => void;
  /** Called once authoritative claim detail loads from `/api/v1/claims/{claim_id}`. */
  onClaimLoaded?: (claim: ClaimDetailResponse) => void;
}

/**
 * Reusable side-panel evidence inspector shared by the structured report (Phase 9)
 * and follow-up Q&A citations (Phase 11). Always fetches strictly by stable `claim_id`
 * and never falls back to text matching or citation numbers.
 */
export function EvidenceInspectorDrawer({
  claimId,
  open,
  onClose,
  onClaimLoaded,
}: EvidenceInspectorDrawerProps) {
  const safeClaimId = claimId ?? '';

  const detailQuery = useQuery({
    queryKey: queryKeys.claims.detail(safeClaimId),
    queryFn: ({ signal }) => getClaimDetail(safeClaimId, signal),
    enabled: open && Boolean(safeClaimId),
    retry: (failureCount, error) => {
      if (error instanceof ApiError && error.status === 404) return false;
      return failureCount < 1;
    },
  });

  useEffect(() => {
    if (detailQuery.data && onClaimLoaded) {
      onClaimLoaded(detailQuery.data);
    }
  }, [detailQuery.data, onClaimLoaded]);

  const loadedClaim = detailQuery.data;

  return (
    <Drawer
      open={open}
      onClose={onClose}
      title="Evidence inspector"
      subtitle={
        <div className="flex flex-wrap items-center gap-2">
          {loadedClaim && <ClaimStatusBadge status={loadedClaim.aggregate_status} />}
          {safeClaimId && (
            <span className="font-mono text-[11px] text-ink-muted">{safeClaimId}</span>
          )}
        </div>
      }
    >
      {!safeClaimId ? (
        <ErrorState
          title="Missing claim identifier"
          message="This report block does not have a valid claim_id linked to it."
        />
      ) : detailQuery.isPending ? (
        <div aria-busy="true" className="space-y-4">
          <div className="rounded-[6px] border border-border-subtle bg-surface p-4">
            <Skeleton className="h-4 w-48" />
            <SkeletonText lines={3} className="mt-3" />
          </div>
          <div className="rounded-[6px] border border-border-subtle bg-surface p-4">
            <Skeleton className="h-4 w-40" />
            <SkeletonText lines={4} className="mt-3" />
          </div>
        </div>
      ) : detailQuery.isError ? (
        <ErrorState
          title={
            detailQuery.error instanceof ApiError && detailQuery.error.status === 404
              ? 'Claim evidence not found'
              : 'Could not load claim evidence'
          }
          message={
            detailQuery.error instanceof ApiError
              ? detailQuery.error.userMessage
              : 'Unable to retrieve stored evidence for this claim ID.'
          }
          onRetry={
            detailQuery.error instanceof ApiError && detailQuery.error.status === 404
              ? undefined
              : () => void detailQuery.refetch()
          }
        />
      ) : (
        <VerificationBreakdown claim={detailQuery.data} />
      )}
    </Drawer>
  );
}
