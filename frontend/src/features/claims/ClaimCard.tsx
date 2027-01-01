import { AlertCircle, Clock, FileText, Link2 } from 'lucide-react';
import { AccessStatusBadge, Badge, Button, ClaimStatusBadge } from '@/components/ui';
import type { ClaimRecord } from '@/types/claim';

function formatClaimType(type: ClaimRecord['claim_type']): string {
  return type.charAt(0).toUpperCase() + type.slice(1);
}

/**
 * Displays a single extracted claim with its verification state, type,
 * qualifications, limitations, linked source/passage counts, and access levels.
 * Unverified claims explicitly render "Awaiting verification" so they are never
 * mistaken for confirmed findings.
 */
export function ClaimCard({
  claim,
  onInspectPassages,
}: {
  claim: ClaimRecord;
  onInspectPassages: (claim: ClaimRecord) => void;
}) {
  const isPendingVerification = claim.verified === false;
  const accessStatuses = Array.from(new Set(claim.source_access_statuses ?? []));
  const sourceCount =
    typeof claim.linked_source_count === 'number' ? claim.linked_source_count : null;
  const passageCount =
    typeof claim.linked_passage_count === 'number' ? claim.linked_passage_count : null;

  return (
    <article className="veritas-card-surface rounded-[6px] border border-border-subtle bg-surface/88 p-5 backdrop-blur-sm transition-colors duration-150 hover:border-border-strong">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          {isPendingVerification ? (
            <Badge
              tone="review"
              icon={<Clock className="h-3.5 w-3.5" />}
              title="This claim has been extracted and is awaiting passage-level verification."
            >
              Awaiting verification
            </Badge>
          ) : (
            <ClaimStatusBadge status={claim.aggregate_status} />
          )}

          <Badge tone="neutral">{formatClaimType(claim.claim_type)}</Badge>
        </div>

        <span className="font-mono text-[11px] text-ink-muted">{claim.id}</span>
      </div>

      <p className="mt-3.5 font-serif text-[1.03rem] leading-[1.58] break-words whitespace-pre-wrap text-ink">
        {claim.claim_text}
      </p>

      {!isPendingVerification && claim.verification_rationale && (
        <p className="mt-3 text-xs leading-relaxed text-ink-secondary">
          <span className="font-medium text-ink">Verifier rationale: </span>
          {claim.verification_rationale}
        </p>
      )}

      {!isPendingVerification && claim.aggregate_status === 'supported' && (
        <p className="mt-2 text-[11px] text-ink-muted">
          Supported by collected source passages; does not guarantee universal truth.
        </p>
      )}

      {claim.qualifications.length > 0 && (
        <div className="mt-3.5 rounded-[4px] border border-white/[0.08] bg-paper/60 px-3.5 py-2.5">
          <p className="text-[11px] font-medium text-ink-muted">Qualifications</p>
          <ul className="mt-1.5 list-disc space-y-1 pl-4 text-xs leading-relaxed text-ink-secondary">
            {claim.qualifications.map((item, idx) => (
              <li key={idx}>{item}</li>
            ))}
          </ul>
        </div>
      )}

      {claim.limitations && claim.limitations.length > 0 && (
        <div className="mt-3 rounded-[4px] border border-disputed-border bg-disputed-bg/70 px-3.5 py-2.5">
          <p className="flex items-center gap-1.5 text-[11px] font-medium text-disputed">
            <AlertCircle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            <span>Limitations</span>
          </p>
          <ul className="mt-1.5 list-disc space-y-1 pl-4 text-xs leading-relaxed text-ink-secondary">
            {claim.limitations.map((item, idx) => (
              <li key={idx}>{item}</li>
            ))}
          </ul>
        </div>
      )}

      <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-white/[0.07] pt-3">
        <div className="flex flex-wrap items-center gap-2">
          {sourceCount !== null && (
            <span className="inline-flex items-center gap-1 text-xs text-ink-secondary tabular-nums">
              <Link2 className="h-3.5 w-3.5 text-ink-muted" aria-hidden="true" />
              {sourceCount} {sourceCount === 1 ? 'source' : 'sources'}
            </span>
          )}

          {passageCount !== null && (
            <span className="inline-flex items-center gap-1 text-xs text-ink-secondary tabular-nums">
              <FileText className="h-3.5 w-3.5 text-ink-muted" aria-hidden="true" />
              {passageCount} {passageCount === 1 ? 'passage' : 'passages'}
            </span>
          )}

          {accessStatuses.map((status) => (
            <AccessStatusBadge key={status} status={status} />
          ))}
        </div>

        <Button
          variant="ghost"
          size="sm"
          onClick={() => onInspectPassages(claim)}
          leftIcon={<FileText className="h-3.5 w-3.5" />}
        >
          Inspect passages
        </Button>
      </div>
    </article>
  );
}
