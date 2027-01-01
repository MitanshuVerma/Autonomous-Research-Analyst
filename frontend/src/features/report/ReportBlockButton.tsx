import { SearchCheck } from 'lucide-react';
import { ClaimStatusBadge } from '@/components/ui';
import { cn } from '@/lib/cn';
import type { AggregateClaimStatus } from '@/types/api';
import type { ReportBlock, ReportReference } from '@/types/report';

/**
 * Clickable, keyboard-accessible factual claim block inside the structured report.
 * Always resolves evidence strictly via `block.claim_id` — never text or citation numbers.
 */
export function ReportBlockButton({
  block,
  resolvedStatus,
  referencesById,
  isSelected,
  onSelect,
}: {
  block: ReportBlock;
  resolvedStatus?: AggregateClaimStatus | null;
  referencesById: Map<string, ReportReference>;
  isSelected: boolean;
  onSelect: (claimId: string) => void;
}) {
  const claimId = block.claim_id ?? '';
  const displayStatus = resolvedStatus ?? block.claim_status ?? null;
  const statusMismatch =
    Boolean(resolvedStatus) && Boolean(block.claim_status) && resolvedStatus !== block.claim_status;

  const citationLabels = (block.source_ids ?? []).map((id) => {
    const ref = referencesById.get(id);
    return ref?.citation_key ?? id;
  });

  return (
    <button
      type="button"
      onClick={() => onSelect(claimId)}
      aria-pressed={isSelected}
      data-claim-id={claimId}
      className={cn(
        'group block w-full cursor-pointer rounded-[6px] border p-4 text-left transition-colors duration-150 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#38bdf8]',
        isSelected
          ? 'border-white/45 bg-white/[0.09] shadow-[0_0_0_1px_rgba(255,255,255,0.14)]'
          : 'border-white/[0.09] bg-paper/55 hover:border-white/25 hover:bg-white/[0.05]',
      )}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          {displayStatus && <ClaimStatusBadge status={displayStatus} />}
          <span className="font-mono text-[11px] text-ink-muted">{claimId}</span>
          {statusMismatch && (
            <span className="text-[11px] text-review">(synced with latest verification)</span>
          )}
        </div>

        <span
          className={cn(
            'inline-flex items-center gap-1 text-[11px] font-medium transition-colors duration-150',
            isSelected ? 'text-ink' : 'text-ink-muted group-hover:text-ink',
          )}
        >
          <SearchCheck className="h-3.5 w-3.5" aria-hidden="true" />
          <span>{isSelected ? 'Inspecting evidence' : 'Inspect evidence'}</span>
        </span>
      </div>

      <p className="mt-2.5 font-serif text-[1rem] leading-[1.65] text-ink">{block.text}</p>

      {citationLabels.length > 0 && (
        <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
          {citationLabels.map((label) => (
            <span
              key={label}
              className="rounded-[3px] border border-white/10 bg-white/[0.04] px-1.5 py-0.5 font-mono text-[11px] text-ink-secondary"
            >
              {label}
            </span>
          ))}
        </div>
      )}
    </button>
  );
}
