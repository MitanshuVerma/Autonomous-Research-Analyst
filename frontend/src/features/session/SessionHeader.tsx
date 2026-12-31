import { AlertCircle, CheckCircle2, XCircle } from 'lucide-react';
import { motion } from 'motion/react';
import { useState } from 'react';
import { Button, Dialog, InlineCode, PageTitle, Prose, SessionStatusBadge } from '@/components/ui';
import { EASE_OUT } from '@/lib/motion';
import { isSessionCancellable, type ResearchSession } from '@/types/session';

function formatTimestamp(iso: string | null): string {
  if (!iso) return 'Unavailable';
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) return 'Unavailable';
  return parsed.toLocaleString(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

export function SessionHeader({
  session,
  onCancel,
  isCancelling,
  cancelError,
}: {
  session: ResearchSession;
  onCancel: () => void;
  isCancelling: boolean;
  cancelError: string | null;
}) {
  const [confirmOpen, setConfirmOpen] = useState(false);
  const canCancel = isSessionCancellable(session.status);

  return (
    <motion.header
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.36, ease: EASE_OUT }}
      className="space-y-4"
    >
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="max-w-3xl">
          <PageTitle className="text-[1.75rem] sm:text-[2.125rem]">
            {session.research_question}
          </PageTitle>
          <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1.5 text-xs text-ink-muted">
            <span className="tabular-nums">Created {formatTimestamp(session.created_at)}</span>
            {session.completed_at && (
              <span className="tabular-nums">
                Completed {formatTimestamp(session.completed_at)}
              </span>
            )}
            <span>
              ID: <InlineCode className="text-[11px]">{session.id}</InlineCode>
            </span>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <SessionStatusBadge status={session.status} />
          {canCancel && (
            <Button
              variant="danger"
              size="sm"
              onClick={() => setConfirmOpen(true)}
              disabled={isCancelling}
            >
              Cancel session
            </Button>
          )}
        </div>
      </div>

      {session.status === 'failed' && (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-[6px] border border-contradicted-border bg-contradicted-bg px-4 py-3 text-sm text-contradicted"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <div>
            <p className="font-medium">Research session failed</p>
            <p className="mt-0.5 text-sm text-[#fca5a5]">
              {session.error_summary || 'An unexpected error interrupted this workflow.'}
            </p>
          </div>
        </div>
      )}

      {session.status === 'cancelled' && (
        <div
          role="status"
          className="flex items-start gap-2.5 rounded-[6px] border border-unsupported-border bg-unsupported-bg px-4 py-3 text-sm text-unsupported"
        >
          <XCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <p>
            This session was cancelled. Any completed artifacts captured before cancellation remain
            read-only.
          </p>
        </div>
      )}

      {session.status === 'completed' && (
        <div
          role="status"
          className="flex items-start gap-2.5 rounded-[6px] border border-supported-border bg-supported-bg px-4 py-3 text-sm text-supported"
        >
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <p>
            Session completed. Inspect claims, evidence relations, and unresolved gaps before
            relying on report conclusions.
          </p>
        </div>
      )}

      {cancelError && (
        <p role="alert" className="text-sm font-medium text-contradicted">
          {cancelError}
        </p>
      )}

      <Dialog
        open={confirmOpen}
        onClose={() => setConfirmOpen(false)}
        title="Cancel this research session?"
        description="Active planning or search tasks will stop. Completed artifacts remain available to inspect."
        footer={
          <>
            <Button variant="ghost" onClick={() => setConfirmOpen(false)} disabled={isCancelling}>
              Keep running
            </Button>
            <Button
              variant="danger"
              isLoading={isCancelling}
              onClick={() => {
                onCancel();
                setConfirmOpen(false);
              }}
            >
              Confirm cancellation
            </Button>
          </>
        }
      >
        <Prose>
          Cancellation cannot be undone. You can start a new session with the same question from the
          research home page at any time.
        </Prose>
      </Dialog>
    </motion.header>
  );
}
