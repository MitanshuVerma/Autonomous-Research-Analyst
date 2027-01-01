import { useMutation } from '@tanstack/react-query';
import {
  AlertTriangle,
  HelpCircle,
  Info,
  MessageSquare,
  Scale,
  SearchCheck,
  Send,
} from 'lucide-react';
import { useState, type FormEvent } from 'react';
import { ApiError } from '@/api/client';
import { askFollowUp } from '@/api/followUps';
import { Badge, Button, ClaimStatusBadge, EvidenceRelationBadge, Textarea } from '@/components/ui';
import { EvidenceInspectorDrawer } from '@/features/evidence-inspector';
import type { FollowUpCitation, FollowUpMessage } from '@/types/followUp';

const MAX_FOLLOW_UP_LENGTH = 1000;

function hasContradiction(message: FollowUpMessage): boolean {
  if (message.has_contradictory_evidence) return true;
  return (message.citations ?? []).some(
    (c) =>
      c.relation === 'contradicts' ||
      c.claim_status === 'disputed' ||
      c.claim_status === 'contradicted',
  );
}

/**
 * Session-scoped follow-up Q&A grounded strictly in the stored research set.
 * - Keeps message history keyed strictly by `sessionId` (zero cross-session leakage).
 * - Renders "insufficient evidence in this research set" distinctly.
 * - Preserves contradictory evidence explicitly.
 * - Clicking any citation opens the shared EvidenceInspectorDrawer by stable `claim_id`.
 */
export function FollowUpPanel({
  sessionId,
  onInspectClaim,
}: {
  sessionId: string;
  /** Optional override when parent already hosts EvidenceInspectorDrawer. */
  onInspectClaim?: (claimId: string) => void;
}) {
  const [histories, setHistories] = useState<Record<string, FollowUpMessage[]>>({});
  const [draft, setDraft] = useState('');
  const [validationError, setValidationError] = useState<string | null>(null);
  const [localClaimId, setLocalClaimId] = useState<string | null>(null);

  const messages = histories[sessionId] ?? [];

  const handleCitationClick = (citation: FollowUpCitation) => {
    if (onInspectClaim) {
      onInspectClaim(citation.claim_id);
    } else {
      setLocalClaimId(citation.claim_id);
    }
  };

  const askMutation = useMutation({
    mutationFn: (question: string) => askFollowUp(sessionId, { question }),
    onSuccess: (response, submittedQuestion) => {
      const targetSessionId = response.session_id || sessionId;
      const userMsg: FollowUpMessage = {
        id: `${response.id}-user`,
        role: 'user',
        text: submittedQuestion,
        created_at: response.created_at,
      };
      const assistantMsg: FollowUpMessage = {
        id: response.id,
        role: 'assistant',
        text: response.answer_blocks.join('\n\n'),
        blocks: response.answer_blocks,
        citations: response.citations,
        insufficient_evidence: response.insufficient_evidence,
        has_contradictory_evidence: response.has_contradictory_evidence,
        used_new_search: response.used_new_search,
        created_at: response.created_at,
      };

      setHistories((prev) => ({
        ...prev,
        [targetSessionId]: [...(prev[targetSessionId] ?? []), userMsg, assistantMsg],
      }));
      setDraft('');
      setValidationError(null);
    },
  });

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault();
    const trimmed = draft.trim();
    if (!trimmed) {
      setValidationError('Enter a follow-up question about this research set.');
      return;
    }
    if (trimmed.length > MAX_FOLLOW_UP_LENGTH) {
      setValidationError(
        `Follow-up questions must be ${MAX_FOLLOW_UP_LENGTH} characters or fewer.`,
      );
      return;
    }
    setValidationError(null);
    askMutation.mutate(trimmed);
  };

  const requestError =
    askMutation.error instanceof ApiError
      ? askMutation.error.userMessage
      : askMutation.isError
        ? 'Could not answer your follow-up question. Try again shortly.'
        : null;

  return (
    <section
      aria-labelledby="follow-up-heading"
      className="veritas-card-surface rounded-[6px] border border-border-subtle bg-surface/85 backdrop-blur-sm"
    >
      <div className="space-y-1 border-b border-white/[0.08] px-4 py-3.5 sm:px-5">
        <div className="flex flex-wrap items-center gap-2">
          <h3
            id="follow-up-heading"
            className="flex items-center gap-2 font-serif text-base font-medium text-ink"
          >
            <MessageSquare className="h-4 w-4 text-ink-muted" aria-hidden="true" />
            <span>Follow-up Q&amp;A</span>
          </h3>
          <Badge tone="neutral">Stored research set</Badge>
        </div>

        <p className="flex items-start gap-1.5 text-xs text-ink-muted">
          <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span>
            Answers are grounded only in this session&apos;s stored sources and verified claims. No
            live web search runs unless explicitly noted on a reply.
          </span>
        </p>
      </div>

      <div className="space-y-4 px-4 py-4 sm:px-5">
        {messages.length > 0 && (
          <div className="space-y-4" aria-label="Follow-up conversation">
            {messages.map((message) => {
              if (message.role === 'user') {
                return (
                  <div
                    key={message.id}
                    className="ml-auto max-w-2xl rounded-[6px] border border-white/[0.14] bg-white/[0.07] px-4 py-3 text-sm text-ink"
                  >
                    {message.text}
                  </div>
                );
              }

              const showsContradiction = hasContradiction(message);

              return (
                <article
                  key={message.id}
                  className="space-y-3 rounded-[6px] border border-white/[0.09] bg-paper/70 p-4"
                >
                  <div className="flex flex-wrap items-center gap-2">
                    {message.insufficient_evidence && (
                      <Badge tone="review" icon={<HelpCircle className="h-3.5 w-3.5" />}>
                        Insufficient evidence in this research set
                      </Badge>
                    )}

                    {showsContradiction && (
                      <Badge tone="disputed" icon={<Scale className="h-3.5 w-3.5" />}>
                        Contradictory evidence preserved
                      </Badge>
                    )}

                    {message.used_new_search ? (
                      <Badge tone="accent">Bounded follow-up search ran</Badge>
                    ) : (
                      <span className="text-[11px] text-ink-muted">
                        Answered from stored passages only
                      </span>
                    )}
                  </div>

                  {message.insufficient_evidence && (
                    <p className="flex items-start gap-2 rounded-[4px] border border-review-border bg-review-bg px-3 py-2 text-xs text-review">
                      <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                      <span>
                        Insufficient evidence in this research set to establish a reliable answer.
                        Consider starting a new session with broader scope if needed.
                      </span>
                    </p>
                  )}

                  <div className="space-y-2 font-serif text-[0.96rem] leading-[1.65] text-ink">
                    {(message.blocks && message.blocks.length > 0
                      ? message.blocks
                      : [message.text]
                    ).map((block, idx) => (
                      <p key={idx}>{block}</p>
                    ))}
                  </div>

                  {message.citations && message.citations.length > 0 && (
                    <div className="space-y-2 border-t border-white/[0.08] pt-3">
                      <p className="text-[11px] font-medium text-ink-muted">
                        Linked evidence claims (select to inspect)
                      </p>
                      <div className="flex flex-wrap gap-2">
                        {message.citations.map((citation, idx) => (
                          <button
                            key={`${message.id}-${citation.claim_id}-${idx}`}
                            type="button"
                            onClick={() => handleCitationClick(citation)}
                            className="inline-flex cursor-pointer flex-wrap items-center gap-1.5 rounded-[4px] border border-white/[0.12] bg-surface/80 px-2.5 py-1.5 text-xs text-ink transition-colors duration-150 hover:border-white/30 hover:bg-white/[0.08] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#38bdf8]"
                          >
                            <SearchCheck
                              className="h-3.5 w-3.5 text-ink-muted"
                              aria-hidden="true"
                            />
                            <span className="font-mono text-[11px]">
                              {citation.label || citation.claim_id}
                            </span>
                            {citation.claim_status && (
                              <ClaimStatusBadge status={citation.claim_status} />
                            )}
                            {citation.relation && (
                              <EvidenceRelationBadge relation={citation.relation} />
                            )}
                          </button>
                        ))}
                      </div>
                    </div>
                  )}
                </article>
              );
            })}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-2.5" noValidate>
          <Textarea
            aria-label="Follow-up question"
            placeholder="Ask a follow-up grounded in this session's collected sources and claims…"
            value={draft}
            onChange={(event) => {
              setDraft(event.target.value);
              if (validationError) setValidationError(null);
            }}
            rows={2}
            hasError={Boolean(validationError)}
            disabled={askMutation.isPending}
          />

          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="font-mono text-[11px] text-ink-muted tabular-nums">
              {draft.length} / {MAX_FOLLOW_UP_LENGTH}
            </span>

            <Button
              type="submit"
              variant="primary"
              size="sm"
              isLoading={askMutation.isPending}
              rightIcon={<Send className="h-3.5 w-3.5" />}
            >
              Ask follow-up
            </Button>
          </div>

          {validationError && (
            <p role="alert" className="text-xs text-contradicted">
              {validationError}
            </p>
          )}

          {requestError && (
            <p role="alert" className="text-xs text-contradicted">
              {requestError}
            </p>
          )}
        </form>
      </div>

      {!onInspectClaim && (
        <EvidenceInspectorDrawer
          claimId={localClaimId}
          open={Boolean(localClaimId)}
          onClose={() => setLocalClaimId(null)}
        />
      )}
    </section>
  );
}
