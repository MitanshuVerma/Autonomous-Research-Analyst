import { Clock } from 'lucide-react';
import { Badge, ClaimStatusBadge } from '@/components/ui';
import { cn } from '@/lib/cn';
import { AGGREGATE_CLAIM_STATUSES, type AggregateClaimStatus } from '@/types/api';
import type { ClaimRecord } from '@/types/claim';

export type ClaimStatusFilter = AggregateClaimStatus | 'awaiting_verification' | 'all';

/**
 * Displays counts for all five aggregate claim statuses (plus awaiting verification)
 * using icon + text + count (never color alone) and lets users filter the claims list.
 */
export function VerificationSummaryBar({
  claims,
  activeFilter,
  onFilterChange,
}: {
  claims: ClaimRecord[];
  activeFilter: ClaimStatusFilter;
  onFilterChange: (next: ClaimStatusFilter) => void;
}) {
  const counts: Record<AggregateClaimStatus, number> = {
    supported: 0,
    contradicted: 0,
    unsupported: 0,
    disputed: 0,
    needs_review: 0,
  };
  let pendingCount = 0;

  for (const claim of claims) {
    if (claim.verified === false) {
      pendingCount += 1;
    } else {
      counts[claim.aggregate_status] += 1;
    }
  }

  const toggleFilter = (target: ClaimStatusFilter) => {
    onFilterChange(activeFilter === target ? 'all' : target);
  };

  return (
    <div
      role="group"
      aria-label="Filter claims by verification status"
      className="flex flex-wrap items-center gap-2 rounded-[6px] border border-border-subtle bg-surface/65 p-3"
    >
      <button
        type="button"
        onClick={() => onFilterChange('all')}
        aria-pressed={activeFilter === 'all'}
        className={cn(
          'inline-flex cursor-pointer items-center gap-1.5 rounded-[4px] border px-2.5 py-1 text-xs font-medium transition-colors duration-150',
          activeFilter === 'all'
            ? 'border-white/30 bg-white/[0.1] text-ink'
            : 'border-white/[0.08] bg-transparent text-ink-secondary hover:bg-white/[0.05] hover:text-ink',
        )}
      >
        <span>All</span>
        <span className="font-mono text-[11px] tabular-nums">{claims.length}</span>
      </button>

      {AGGREGATE_CLAIM_STATUSES.map((status) => {
        const isActive = activeFilter === status;
        return (
          <button
            key={status}
            type="button"
            onClick={() => toggleFilter(status)}
            aria-pressed={isActive}
            className={cn(
              'inline-flex cursor-pointer items-center gap-1.5 rounded-[4px] border px-1.5 py-0.5 transition-colors duration-150',
              isActive
                ? 'border-white/35 bg-white/[0.08]'
                : 'border-transparent bg-transparent hover:border-white/[0.1] hover:bg-white/[0.04]',
            )}
          >
            <ClaimStatusBadge status={status} />
            <span className="pr-1 font-mono text-[11px] text-ink-secondary tabular-nums">
              {counts[status]}
            </span>
          </button>
        );
      })}

      {pendingCount > 0 && (
        <button
          type="button"
          onClick={() => toggleFilter('awaiting_verification')}
          aria-pressed={activeFilter === 'awaiting_verification'}
          className={cn(
            'inline-flex cursor-pointer items-center gap-1.5 rounded-[4px] border px-1.5 py-0.5 transition-colors duration-150',
            activeFilter === 'awaiting_verification'
              ? 'border-white/35 bg-white/[0.08]'
              : 'border-transparent bg-transparent hover:border-white/[0.1] hover:bg-white/[0.04]',
          )}
        >
          <Badge tone="review" icon={<Clock className="h-3.5 w-3.5" />}>
            Awaiting verification
          </Badge>
          <span className="pr-1 font-mono text-[11px] text-ink-secondary tabular-nums">
            {pendingCount}
          </span>
        </button>
      )}
    </div>
  );
}
