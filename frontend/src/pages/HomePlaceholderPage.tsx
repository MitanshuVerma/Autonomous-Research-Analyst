import { ArrowRight, CheckCircle2, CircleAlert, Loader2, RefreshCw } from 'lucide-react';
import { Link } from 'react-router-dom';
import { ApiError } from '@/api/client';
import { getApiBaseUrl } from '@/api/config';
import { useHealthQuery } from '@/api/useHealthQuery';
import { ErrorState } from '@/components/feedback';
import { PageContainer } from '@/components/layout';
import {
  Button,
  Card,
  CardBody,
  CardHeader,
  InlineCode,
  PageTitle,
  Prose,
  SectionTitle,
} from '@/components/ui';

export function HomePlaceholderPage() {
  const healthQuery = useHealthQuery();

  const errorMessage =
    healthQuery.error instanceof ApiError
      ? healthQuery.error.userMessage
      : 'Unable to reach the backend health endpoint.';

  return (
    <PageContainer className="py-10 sm:py-14">
      <div className="max-w-2xl">
        <PageTitle>Evidence-grounded academic research workspace</PageTitle>
        <Prose className="mt-4">
          Break a complex research question into an approved plan, collect sources with explicit
          access levels, and verify individual claims directly against stored passages.
        </Prose>
        <div className="mt-6 flex flex-wrap items-center gap-3">
          <Link to="/design-system" className="no-underline">
            <Button variant="primary" rightIcon={<ArrowRight className="h-4 w-4" />}>
              Inspect UI components
            </Button>
          </Link>
          <Link to="/sessions/demo-preview" className="no-underline">
            <Button variant="secondary">Preview session shell</Button>
          </Link>
        </div>
      </div>

      <Card className="mt-10">
        <CardHeader className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <SectionTitle>Backend connection</SectionTitle>
            <p className="mt-1.5 text-sm text-ink-muted">
              Endpoint: <InlineCode>GET {getApiBaseUrl()}/api/v1/health</InlineCode>
            </p>
          </div>
          <Button
            variant="secondary"
            size="sm"
            onClick={() => void healthQuery.refetch()}
            isLoading={healthQuery.isFetching}
            leftIcon={<RefreshCw className="h-3.5 w-3.5" />}
          >
            Recheck
          </Button>
        </CardHeader>

        <CardBody aria-live="polite" role="status">
          {healthQuery.isPending ? (
            <div className="flex items-center gap-2.5 text-sm text-ink-secondary">
              <Loader2 className="h-4 w-4 animate-spin text-accent" aria-hidden="true" />
              <span>Checking backend availability…</span>
            </div>
          ) : healthQuery.isError ? (
            <ErrorState
              title="Backend unavailable"
              message={errorMessage}
              onRetry={() => void healthQuery.refetch()}
            />
          ) : (
            <div className="flex items-start gap-2.5 rounded-[4px] border border-supported-border bg-supported-bg px-4 py-3 text-sm text-supported">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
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
        </CardBody>
      </Card>

      <section
        aria-labelledby="scope-note-heading"
        className="mt-8 border-t border-border-subtle pt-8"
      >
        <div className="flex items-start gap-2.5">
          <CircleAlert className="mt-1 h-4 w-4 shrink-0 text-ink-muted" aria-hidden="true" />
          <div>
            <h2 id="scope-note-heading" className="font-serif text-lg font-medium text-ink">
              Primary demo question
            </h2>
            <p className="mt-2 max-w-[68ch] font-serif text-base italic leading-relaxed text-ink-secondary">
              “When is retrieval-augmented generation (RAG) preferable to fine-tuning for enterprise
              question answering, and what trade-offs should a team consider?”
            </p>
          </div>
        </div>
      </section>
    </PageContainer>
  );
}
