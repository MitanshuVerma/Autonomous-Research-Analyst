import { useQuery } from '@tanstack/react-query';
import { AlertCircle, CheckCircle2, Loader2, RefreshCw } from 'lucide-react';
import { ApiError } from '@/api/client';
import { getApiBaseUrl, isMockApiEnabled } from '@/api/config';
import { getHealth } from '@/api/health';

export function HomePlaceholderPage() {
  const mockMode = isMockApiEnabled();
  const healthQuery = useQuery({
    queryKey: ['health'],
    queryFn: ({ signal }) => getHealth(signal),
    retry: false,
  });

  const errorMessage =
    healthQuery.error instanceof ApiError
      ? healthQuery.error.userMessage
      : 'Unable to reach the backend health endpoint.';

  return (
    <div className="min-h-screen bg-paper text-ink">
      <header className="border-b border-border-subtle bg-surface">
        <div className="mx-auto flex max-w-5xl items-center justify-between px-6 py-4">
          <div className="flex items-baseline gap-2.5">
            <span className="font-serif text-xl font-semibold tracking-tight text-ink">
              Veritas Research
            </span>
            <span className="font-mono text-[11px] uppercase tracking-wider text-ink-muted">
              Phase 0 Setup
            </span>
          </div>

          {mockMode && (
            <span className="rounded border border-disputed-border bg-disputed-bg px-2.5 py-1 text-xs font-medium text-disputed">
              Demo / Mock Mode
            </span>
          )}
        </div>
      </header>

      <main className="mx-auto max-w-5xl px-6 py-12">
        <div className="max-w-2xl">
          <h1 className="font-serif text-4xl font-medium leading-tight tracking-tight text-ink">
            Evidence-grounded academic research workspace
          </h1>
          <p className="mt-4 text-base leading-relaxed text-ink-secondary">
            Frontend foundation initialized with React, TypeScript, Vite, Tailwind CSS, strict
            linting, and a typed API client aligned to the Veritas Research backend contract.
          </p>
        </div>

        <section
          aria-labelledby="backend-health-heading"
          className="mt-10 rounded-md border border-border-subtle bg-surface p-6"
        >
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div>
              <h2 id="backend-health-heading" className="font-serif text-lg font-medium text-ink">
                Backend connection check
              </h2>
              <p className="mt-1 font-mono text-xs text-ink-muted">
                GET {getApiBaseUrl()}/api/v1/health
              </p>
            </div>

            <button
              type="button"
              onClick={() => void healthQuery.refetch()}
              disabled={healthQuery.isFetching}
              className="inline-flex cursor-pointer items-center gap-2 rounded border border-border-strong bg-surface px-3 py-1.5 text-sm font-medium text-ink transition-[background-color,transform] duration-150 ease-[var(--ease-out)] hover:bg-surface-muted active:scale-[0.97] disabled:cursor-not-allowed disabled:opacity-60"
            >
              <RefreshCw
                className={`h-3.5 w-3.5 ${healthQuery.isFetching ? 'animate-spin' : ''}`}
              />
              Recheck
            </button>
          </div>

          <div className="mt-5 border-t border-border-subtle pt-4" role="status" aria-live="polite">
            {healthQuery.isPending ? (
              <div className="flex items-center gap-2.5 text-sm text-ink-secondary">
                <Loader2 className="h-4 w-4 animate-spin text-accent" />
                <span>Checking backend availability…</span>
              </div>
            ) : healthQuery.isError ? (
              <div className="flex items-start gap-2.5 rounded border border-contradicted-border bg-contradicted-bg px-3.5 py-3 text-sm text-contradicted">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                <div>
                  <p className="font-medium">Backend unavailable</p>
                  <p className="mt-0.5 text-xs opacity-90">{errorMessage}</p>
                </div>
              </div>
            ) : (
              <div className="flex items-start gap-2.5 rounded border border-supported-border bg-supported-bg px-3.5 py-3 text-sm text-supported">
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
                <div>
                  <p className="font-medium">
                    Status: {healthQuery.data.status}
                    {healthQuery.data.mock ? ' (mock response)' : ''}
                  </p>
                  {healthQuery.data.service && (
                    <p className="mt-0.5 font-mono text-xs opacity-90">
                      service: {healthQuery.data.service}
                      {healthQuery.data.version ? ` · version: ${healthQuery.data.version}` : ''}
                    </p>
                  )}
                </div>
              </div>
            )}
          </div>
        </section>

        <section
          aria-labelledby="demo-question-heading"
          className="mt-6 rounded-md border border-border-subtle bg-surface-muted/60 p-5"
        >
          <h2
            id="demo-question-heading"
            className="text-xs font-semibold uppercase tracking-wider text-ink-muted"
          >
            Primary Demo Question
          </h2>
          <p className="mt-2 font-serif text-base italic text-ink">
            “When is retrieval-augmented generation (RAG) preferable to fine-tuning for enterprise
            question answering, and what trade-offs should a team consider?”
          </p>
        </section>
      </main>
    </div>
  );
}
