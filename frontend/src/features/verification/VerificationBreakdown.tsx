import { CheckCircle2, FileText, Info, MessageSquareText, Scale, XCircle } from 'lucide-react';
import { EmptyState } from '@/components/feedback';
import { Badge, ClaimStatusBadge } from '@/components/ui';
import type { ClaimDetailResponse, ClaimEvidenceItem } from '@/types/claim';
import { EvidenceItemCard } from './EvidenceItemCard';

interface EvidenceGroupProps {
  title: string;
  description: string;
  items: ClaimEvidenceItem[];
  tone: 'supported' | 'contradicted' | 'neutral';
  showRelation: boolean;
}

function EvidenceGroup({ title, description, items, tone, showRelation }: EvidenceGroupProps) {
  if (items.length === 0) return null;

  const Icon =
    tone === 'supported' ? CheckCircle2 : tone === 'contradicted' ? XCircle : MessageSquareText;

  return (
    <section className="space-y-3" aria-label={title}>
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/[0.08] pb-2">
        <div className="space-y-0.5">
          <div className="flex items-center gap-2">
            <Badge tone={tone} icon={<Icon className="h-3.5 w-3.5" />}>
              {title}
            </Badge>
            <span className="font-mono text-xs text-ink-muted tabular-nums">{items.length}</span>
          </div>
          <p className="text-xs text-ink-muted">{description}</p>
        </div>
      </div>

      <div className="space-y-3.5">
        {items.map((item) => (
          <EvidenceItemCard key={item.id} item={item} showRelation={showRelation} />
        ))}
      </div>
    </section>
  );
}

/**
 * Displays the complete verification breakdown for a single claim:
 * - Aggregate status + scoping caveat ("supported by collected passages, not guaranteed true")
 * - Prominent disagreement notice when conflicting evidence exists
 * - Concise verifier rationale
 * - Supporting, contradicting, and other (mentions_only / unrelated / unclear) passages grouped separately
 */
export function VerificationBreakdown({ claim }: { claim: ClaimDetailResponse }) {
  const isPendingVerification = claim.verified === false;

  const supporting = claim.evidence.filter((e) => e.relation === 'supports');
  const contradicting = claim.evidence.filter((e) => e.relation === 'contradicts');
  const other = claim.evidence.filter(
    (e) => e.relation === 'mentions_only' || e.relation === 'unrelated' || e.relation === 'unclear',
  );

  const hasDisagreement =
    claim.aggregate_status === 'disputed' || (supporting.length > 0 && contradicting.length > 0);

  return (
    <div className="space-y-5">
      <div className="space-y-3 rounded-[6px] border border-white/[0.1] bg-paper/70 p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <p className="text-[11px] font-medium text-ink-muted">Claim statement</p>
          {!isPendingVerification && <ClaimStatusBadge status={claim.aggregate_status} />}
        </div>

        <p className="font-serif text-[0.98rem] leading-[1.6] break-words whitespace-pre-wrap text-ink">
          {claim.claim_text}
        </p>

        {!isPendingVerification && claim.aggregate_status === 'supported' && (
          <p className="flex items-start gap-2 rounded-[4px] border border-white/[0.08] bg-white/[0.03] px-3 py-2 text-xs text-ink-secondary">
            <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-ink-muted" aria-hidden="true" />
            <span>
              Supported means supported by collected source passages — it does not guarantee
              universal truth or complete literature coverage.
            </span>
          </p>
        )}

        {hasDisagreement && (
          <p className="flex items-start gap-2 rounded-[4px] border border-disputed-border bg-disputed-bg px-3 py-2 text-xs text-disputed">
            <Scale className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            <span>
              Evidence disagreement preserved: collected passages include both supporting and
              contradicting findings.
            </span>
          </p>
        )}

        {claim.verification_rationale && (
          <div className="border-t border-white/[0.08] pt-3">
            <p className="text-[11px] font-medium text-ink-muted">Verification rationale</p>
            <p className="mt-1 text-xs leading-relaxed text-ink-secondary">
              {claim.verification_rationale}
            </p>
          </div>
        )}
      </div>

      {claim.evidence.length === 0 ? (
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
        <div className="space-y-6">
          <EvidenceGroup
            title="Supporting passages"
            description="Passages assessed as directly supporting the claim within their stated scope."
            items={supporting}
            tone="supported"
            showRelation={!isPendingVerification}
          />

          <EvidenceGroup
            title="Contradicting passages"
            description="Passages assessed as directly conflicting with the claim. Preserved alongside supporting evidence."
            items={contradicting}
            tone="contradicted"
            showRelation={!isPendingVerification}
          />

          <EvidenceGroup
            title="Other assessed passages"
            description="Passages labeled mentions only, unrelated, or unclear — insufficient to establish or refute the claim."
            items={other}
            tone="neutral"
            showRelation={!isPendingVerification}
          />
        </div>
      )}
    </div>
  );
}
