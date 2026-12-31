import { AlertTriangle, FlaskConical } from 'lucide-react';
import { ApiError } from '@/api/client';
import { isMockApiEnabled } from '@/api/config';
import { useHealthQuery } from '@/api/useHealthQuery';
import { Button } from '@/components/ui/Button';

export function ConnectionBanner() {
  const mockMode = isMockApiEnabled();
  const healthQuery = useHealthQuery();

  if (mockMode) {
    return (
      <div role="status" className="border-b border-disputed-border bg-disputed-bg text-disputed">
        <div className="mx-auto flex max-w-6xl items-center gap-2 px-4 py-2 text-xs font-medium sm:px-6">
          <FlaskConical className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span>
            Demo / Mock Mode is active. Responses are simulated locally and are not live searches.
          </span>
        </div>
      </div>
    );
  }

  if (!healthQuery.isError) return null;

  const message =
    healthQuery.error instanceof ApiError
      ? healthQuery.error.userMessage
      : 'Unable to reach the research backend.';

  return (
    <div
      role="alert"
      className="border-b border-contradicted-border bg-contradicted-bg text-contradicted"
    >
      <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-2 px-4 py-2 text-xs sm:px-6">
        <div className="flex items-center gap-2">
          <AlertTriangle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span className="text-[#fca5a5]">{message}</span>
        </div>
        <Button
          variant="ghost"
          size="sm"
          onClick={() => void healthQuery.refetch()}
          isLoading={healthQuery.isFetching}
          className="min-h-7 px-2 text-xs text-contradicted hover:bg-[rgba(239,68,68,0.18)] hover:text-[#fecaca]"
        >
          Retry
        </Button>
      </div>
    </div>
  );
}
