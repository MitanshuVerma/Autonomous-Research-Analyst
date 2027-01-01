import {
  AlertCircle,
  AlertTriangle,
  BookOpen,
  CheckCircle2,
  CircleDashed,
  Clock,
  FileText,
  HelpCircle,
  Link2,
  Lock,
  MessageSquareText,
  MinusCircle,
  Scale,
  XCircle,
} from 'lucide-react';
import type { ComponentType, ReactNode } from 'react';
import type {
  AggregateClaimStatus,
  EvidenceRelation,
  PassageType,
  SessionStatus,
  SourceAccessStatus,
} from '@/types/api';
import { cn } from '@/lib/cn';

export type BadgeTone = 'neutral' | 'accent' | 'supported' | 'contradicted' | 'disputed' | 'review';

const toneClasses: Record<BadgeTone, string> = {
  neutral: 'border-unsupported-border bg-unsupported-bg text-unsupported',
  accent: 'border-review-border bg-accent-soft text-accent',
  supported: 'border-supported-border bg-supported-bg text-supported',
  contradicted: 'border-contradicted-border bg-contradicted-bg text-contradicted',
  disputed: 'border-disputed-border bg-disputed-bg text-disputed',
  review: 'border-review-border bg-review-bg text-review',
};

export function Badge({
  tone = 'neutral',
  icon,
  children,
  className,
  title,
}: {
  tone?: BadgeTone;
  icon?: ReactNode;
  children: ReactNode;
  className?: string;
  title?: string;
}) {
  return (
    <span
      title={title}
      className={cn(
        'inline-flex items-center gap-1.5 rounded-[3px] border px-2 py-0.5 text-xs font-medium leading-5 whitespace-nowrap',
        toneClasses[tone],
        className,
      )}
    >
      {icon && (
        <span className="inline-flex shrink-0 items-center" aria-hidden="true">
          {icon}
        </span>
      )}
      <span>{children}</span>
    </span>
  );
}

type StatusMeta = {
  label: string;
  tone: BadgeTone;
  Icon: ComponentType<{ className?: string }>;
  description: string;
};

const CLAIM_STATUS_META: Record<AggregateClaimStatus, StatusMeta> = {
  supported: {
    label: 'Supported',
    tone: 'supported',
    Icon: CheckCircle2,
    description: 'Supported by collected relevant passages; does not guarantee universal truth.',
  },
  contradicted: {
    label: 'Contradicted',
    tone: 'contradicted',
    Icon: XCircle,
    description: 'Collected relevant passages directly conflict with this claim.',
  },
  unsupported: {
    label: 'Unsupported',
    tone: 'neutral',
    Icon: MinusCircle,
    description: 'Collected sources do not provide enough direct evidence for this claim.',
  },
  disputed: {
    label: 'Disputed',
    tone: 'disputed',
    Icon: Scale,
    description: 'Collected sources contain material evidence on both sides.',
  },
  needs_review: {
    label: 'Needs review',
    tone: 'review',
    Icon: HelpCircle,
    description: 'Verification is incomplete, ambiguous, or awaiting human inspection.',
  },
};

export function ClaimStatusBadge({
  status,
  className,
}: {
  status: AggregateClaimStatus;
  className?: string;
}) {
  const { label, tone, Icon, description } = CLAIM_STATUS_META[status];
  return (
    <Badge
      tone={tone}
      icon={<Icon className="h-3.5 w-3.5" />}
      title={description}
      className={className}
    >
      {label}
    </Badge>
  );
}

const EVIDENCE_RELATION_META: Record<EvidenceRelation, StatusMeta> = {
  supports: {
    label: 'Supports',
    tone: 'supported',
    Icon: CheckCircle2,
    description: 'Passage directly supports the claim within its scope.',
  },
  contradicts: {
    label: 'Contradicts',
    tone: 'contradicted',
    Icon: XCircle,
    description: 'Passage directly conflicts with the claim.',
  },
  mentions_only: {
    label: 'Mentions only',
    tone: 'neutral',
    Icon: MessageSquareText,
    description: 'Passage mentions the topic without establishing the claim.',
  },
  unrelated: {
    label: 'Unrelated',
    tone: 'neutral',
    Icon: MinusCircle,
    description: 'Passage does not address the claim.',
  },
  unclear: {
    label: 'Unclear',
    tone: 'review',
    Icon: AlertTriangle,
    description: 'Evidence is ambiguous or insufficient to judge the claim.',
  },
};

export function EvidenceRelationBadge({
  relation,
  className,
}: {
  relation: EvidenceRelation;
  className?: string;
}) {
  const { label, tone, Icon, description } = EVIDENCE_RELATION_META[relation];
  return (
    <Badge
      tone={tone}
      icon={<Icon className="h-3.5 w-3.5" />}
      title={description}
      className={className}
    >
      {label}
    </Badge>
  );
}

const ACCESS_STATUS_META: Record<SourceAccessStatus, StatusMeta> = {
  full_text_accessible: {
    label: 'Full text',
    tone: 'supported',
    Icon: BookOpen,
    description: 'Full text was lawfully accessible for passage extraction.',
  },
  abstract_only: {
    label: 'Abstract only',
    tone: 'disputed',
    Icon: FileText,
    description: 'Only the abstract was available; the full paper was not checked.',
  },
  metadata_only: {
    label: 'Metadata only',
    tone: 'neutral',
    Icon: Link2,
    description: 'Only bibliographic metadata was accessible.',
  },
  inaccessible: {
    label: 'Inaccessible',
    tone: 'contradicted',
    Icon: Lock,
    description: 'Source content could not be retrieved or accessed.',
  },
};

export function AccessStatusBadge({
  status,
  className,
}: {
  status: SourceAccessStatus;
  className?: string;
}) {
  const { label, tone, Icon, description } = ACCESS_STATUS_META[status];
  return (
    <Badge
      tone={tone}
      icon={<Icon className="h-3.5 w-3.5" />}
      title={description}
      className={className}
    >
      {label}
    </Badge>
  );
}

const PASSAGE_TYPE_META: Record<PassageType, StatusMeta> = {
  full_text: {
    label: 'Full-text passage',
    tone: 'supported',
    Icon: BookOpen,
    description: 'Extracted directly from accessible full text.',
  },
  abstract: {
    label: 'Abstract passage',
    tone: 'disputed',
    Icon: FileText,
    description: 'Extracted from the abstract only — not the full paper.',
  },
  snippet: {
    label: 'Snippet',
    tone: 'review',
    Icon: MessageSquareText,
    description: 'Short excerpt or search snippet; full context may be incomplete.',
  },
};

export function PassageTypeBadge({ type, className }: { type: PassageType; className?: string }) {
  const { label, tone, Icon, description } = PASSAGE_TYPE_META[type];
  return (
    <Badge
      tone={tone}
      icon={<Icon className="h-3.5 w-3.5" />}
      title={description}
      className={className}
    >
      {label}
    </Badge>
  );
}

const SESSION_STATUS_META: Record<SessionStatus, StatusMeta> = {
  draft: { label: 'Draft', tone: 'neutral', Icon: CircleDashed, description: 'Not yet started.' },
  planning: {
    label: 'Planning',
    tone: 'review',
    Icon: Clock,
    description: 'Generating research plan.',
  },
  awaiting_approval: {
    label: 'Awaiting approval',
    tone: 'disputed',
    Icon: AlertTriangle,
    description: 'Review and approve the plan before searches begin.',
  },
  searching: {
    label: 'Searching',
    tone: 'review',
    Icon: Clock,
    description: 'Searching providers.',
  },
  extracting: {
    label: 'Extracting',
    tone: 'review',
    Icon: Clock,
    description: 'Extracting passages and claims.',
  },
  verifying: {
    label: 'Verifying',
    tone: 'review',
    Icon: Clock,
    description: 'Verifying claims against passages.',
  },
  gap_searching: {
    label: 'Gap searching',
    tone: 'review',
    Icon: Clock,
    description: 'Running bounded follow-up search for evidence gaps.',
  },
  generating_report: {
    label: 'Generating report',
    tone: 'review',
    Icon: Clock,
    description: 'Composing cited report.',
  },
  completed: {
    label: 'Completed',
    tone: 'supported',
    Icon: CheckCircle2,
    description: 'Research completed.',
  },
  failed: {
    label: 'Failed',
    tone: 'contradicted',
    Icon: AlertCircle,
    description: 'Research stopped due to an error.',
  },
  cancelled: {
    label: 'Cancelled',
    tone: 'neutral',
    Icon: XCircle,
    description: 'Session was cancelled.',
  },
};

export function SessionStatusBadge({
  status,
  className,
}: {
  status: SessionStatus;
  className?: string;
}) {
  const { label, tone, Icon, description } = SESSION_STATUS_META[status];
  return (
    <Badge
      tone={tone}
      icon={<Icon className="h-3.5 w-3.5" />}
      title={description}
      className={className}
    >
      {label}
    </Badge>
  );
}
