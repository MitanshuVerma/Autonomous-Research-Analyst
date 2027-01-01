import { useMutation, useQueryClient } from '@tanstack/react-query';
import { AlertCircle, CheckCircle2, Sparkles } from 'lucide-react';
import { useState, type FormEvent } from 'react';
import { ApiError } from '@/api/client';
import { queryKeys } from '@/api/queryKeys';
import { editReport } from '@/api/reports';
import { Button } from '@/components/ui';

const QUICK_PROMPTS = [
  'Make the executive summary sharper and more concise',
  'Rewrite the report in simpler language for a student reader',
  'Add a concise key takeaways section at the end',
  'Expand technical depth and highlight open limitations',
];

/**
 * Interactive Gemini-powered report editor. Sends the user's alteration instruction
 * to `/api/v1/sessions/{id}/report/edit`, persists a new report version, and updates
 * the displayed report immediately.
 */
export function ReportEditorBar({ sessionId }: { sessionId: string }) {
  const queryClient = useQueryClient();
  const [instruction, setInstruction] = useState('');
  const [lastSummary, setLastSummary] = useState<string | null>(null);
  const [validationError, setValidationError] = useState<string | null>(null);

  const editMutation = useMutation({
    mutationFn: (prompt: string) => editReport(sessionId, prompt),
    onSuccess: (data) => {
      queryClient.setQueryData(queryKeys.sessions.report(sessionId), data.report);
      setLastSummary(data.edit_summary);
      setInstruction('');
      setValidationError(null);
    },
  });

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault();
    const trimmed = instruction.trim();
    if (trimmed.length < 3) {
      setValidationError('Enter at least 3 characters describing how to update the report.');
      return;
    }
    setValidationError(null);
    setLastSummary(null);
    editMutation.mutate(trimmed);
  };

  const errorMessage =
    validationError ??
    (editMutation.isError
      ? editMutation.error instanceof ApiError
        ? editMutation.error.userMessage
        : 'Could not update the report right now. Please try again.'
      : null);

  return (
    <section
      aria-label="Edit report with AI"
      className="veritas-card-surface rounded-[6px] border border-border-strong bg-surface/88 p-5 backdrop-blur-sm"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Sparkles className="h-4 w-4 text-ink" aria-hidden="true" />
          <h3 className="font-serif text-[1.08rem] font-normal text-ink">
            Edit report with Gemini
          </h3>
        </div>
        <span className="font-mono text-[11px] text-ink-muted">
          Creates a new saved version · preserves citations
        </span>
      </div>

      <form onSubmit={handleSubmit} className="mt-3.5 space-y-3">
        <div className="flex flex-col gap-2.5 sm:flex-row sm:items-end">
          <label htmlFor="report-edit-instruction" className="sr-only">
            Report editing instruction
          </label>
          <textarea
            id="report-edit-instruction"
            rows={2}
            maxLength={2000}
            value={instruction}
            onChange={(event) => {
              setInstruction(event.target.value);
              if (validationError) setValidationError(null);
            }}
            placeholder="Tell Gemini how to change this report — e.g. tighten the intro, reorder sections, simplify jargon, or add a comparison summary..."
            disabled={editMutation.isPending}
            className="min-h-[60px] flex-1 resize-y rounded-[4px] border border-border-strong bg-paper/80 px-3 py-2 text-sm text-ink placeholder:text-ink-muted focus-visible:border-accent disabled:opacity-60"
          />

          <Button
            type="submit"
            variant="primary"
            size="md"
            isLoading={editMutation.isPending}
            leftIcon={<Sparkles className="h-3.5 w-3.5" />}
            className="shrink-0"
          >
            Apply edit
          </Button>
        </div>

        <div className="flex flex-wrap gap-2">
          {QUICK_PROMPTS.map((suggestion) => (
            <button
              key={suggestion}
              type="button"
              disabled={editMutation.isPending}
              onClick={() => setInstruction(suggestion)}
              className="rounded-[4px] border border-white/10 bg-white/[0.03] px-2.5 py-1 text-left text-[11px] text-ink-secondary transition-colors hover:border-white/25 hover:bg-white/[0.06] hover:text-ink disabled:opacity-50"
            >
              {suggestion}
            </button>
          ))}
        </div>

        {errorMessage && (
          <p role="alert" className="inline-flex items-center gap-1.5 text-xs text-contradicted">
            <AlertCircle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            <span>{errorMessage}</span>
          </p>
        )}

        {lastSummary && (
          <p
            role="status"
            className="flex items-start gap-2 rounded-[4px] border border-supported/30 bg-supported/10 px-3 py-2 text-xs text-supported"
          >
            <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            <span>{lastSummary}</span>
          </p>
        )}
      </form>
    </section>
  );
}
