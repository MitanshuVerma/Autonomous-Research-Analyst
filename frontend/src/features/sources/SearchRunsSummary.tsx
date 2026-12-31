import { AlertTriangle, CheckCircle2, Clock, XCircle } from 'lucide-react';
import { Badge } from '@/components/ui';
import type { SearchRunRecord } from '@/types/source';

function runStatusBadge(run: SearchRunRecord) {
  if (run.status === 'completed') {
    return (
      <Badge tone="supported" icon={<CheckCircle2 className="h-3 w-3" />}>
        Completed
      </Badge>
    );
  }
  if (run.status === 'rate_limited') {
    return (
      <Badge tone="disputed" icon={<AlertTriangle className="h-3 w-3" />}>
        Rate limited
      </Badge>
    );
  }
  if (run.status === 'failed') {
    return (
      <Badge tone="contradicted" icon={<XCircle className="h-3 w-3" />}>
        Failed
      </Badge>
    );
  }
  return (
    <Badge tone="review" icon={<Clock className="h-3 w-3" />}>
      {run.status === 'running' ? 'Running' : 'Pending'}
    </Badge>
  );
}

export function SearchRunsSummary({ runs }: { runs: SearchRunRecord[] }) {
  if (runs.length === 0) return null;

  const failedRuns = runs.filter((run) => run.status === 'failed' || run.status === 'rate_limited');

  return (
    <section aria-labelledby="search-runs-heading" className="space-y-3">
      {failedRuns.length > 0 && (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-[6px] border border-disputed-border bg-disputed-bg px-4 py-3 text-sm text-disputed"
        >
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <div className="space-y-1">
            <p className="font-medium">
              Partial provider failure ({failedRuns.length}{' '}
              {failedRuns.length === 1 ? 'search run' : 'search runs'} affected)
            </p>
            <p className="text-xs leading-relaxed text-[#fde68a]">
              Available results from other providers are still shown below. Affected:{' '}
              {failedRuns
                .map((run) => `${run.provider}${run.error_code ? ` (${run.error_code})` : ''}`)
                .join(', ')}
              .
            </p>
          </div>
        </div>
      )}

      <div className="veritas-card-surface rounded-[6px] border border-border-subtle bg-surface/85 backdrop-blur-sm">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/[0.08] px-4 py-3">
          <h3 id="search-runs-heading" className="font-serif text-base font-medium text-ink">
            Search runs
          </h3>
          <span className="font-mono text-xs text-ink-muted tabular-nums">
            {runs.length} {runs.length === 1 ? 'run' : 'runs'}
          </span>
        </div>

        <ul className="divide-y divide-white/[0.07]">
          {runs.map((run) => (
            <li
              key={run.id}
              className="flex flex-col gap-2 px-4 py-3 sm:flex-row sm:items-center sm:justify-between"
            >
              <div className="min-w-0 space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono text-xs font-medium text-ink">{run.provider}</span>
                  {run.sub_question_id && (
                    <span className="rounded-[3px] border border-white/10 bg-white/[0.04] px-1.5 py-0.5 font-mono text-[11px] text-ink-muted">
                      {run.sub_question_id}
                    </span>
                  )}
                  <span className="text-[11px] text-ink-muted tabular-nums">
                    Round {run.round_number}
                  </span>
                </div>
                <p className="truncate font-mono text-xs text-ink-secondary">{run.query}</p>
                {run.error_message && <p className="text-xs text-disputed">{run.error_message}</p>}
              </div>

              <div className="flex shrink-0 items-center gap-3">
                {typeof run.result_count === 'number' && (
                  <span className="font-mono text-xs text-ink-secondary tabular-nums">
                    {run.result_count} {run.result_count === 1 ? 'result' : 'results'}
                  </span>
                )}
                {runStatusBadge(run)}
              </div>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}
