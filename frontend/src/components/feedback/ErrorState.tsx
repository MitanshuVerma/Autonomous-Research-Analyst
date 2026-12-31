import { AlertCircle, RefreshCw } from 'lucide-react';
import { cn } from '@/lib/cn';
import { Button } from '@/components/ui/Button';

export function ErrorState({
  title = 'Unable to load this section',
  message,
  onRetry,
  retryLabel = 'Try again',
  className,
}: {
  title?: string;
  message: string;
  onRetry?: () => void;
  retryLabel?: string;
  className?: string;
}) {
  return (
    <div
      role="alert"
      className={cn(
        'flex flex-col gap-3 rounded-[6px] border border-contradicted-border bg-contradicted-bg px-5 py-4 sm:flex-row sm:items-start sm:justify-between',
        className,
      )}
    >
      <div className="flex items-start gap-3">
        <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-contradicted" aria-hidden="true" />
        <div>
          <p className="text-sm font-medium text-contradicted">{title}</p>
          <p className="mt-1 text-sm leading-relaxed text-[#fca5a5]">{message}</p>
        </div>
      </div>
      {onRetry && (
        <Button
          variant="secondary"
          size="sm"
          onClick={onRetry}
          leftIcon={<RefreshCw className="h-3.5 w-3.5" />}
          className="shrink-0 self-start"
        >
          {retryLabel}
        </Button>
      )}
    </div>
  );
}
