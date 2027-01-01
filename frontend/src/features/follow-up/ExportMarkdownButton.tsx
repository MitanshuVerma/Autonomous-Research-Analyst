import { AlertCircle, Download } from 'lucide-react';
import { useState } from 'react';
import { ApiError } from '@/api/client';
import { exportReportMarkdown } from '@/api/followUps';
import { Button } from '@/components/ui';

/**
 * Triggers a Markdown report download strictly AFTER `/api/v1/sessions/{id}/export.md`
 * succeeds. Shows clear loading and inline error states on failure.
 */
export function ExportMarkdownButton({ sessionId }: { sessionId: string }) {
  const [isExporting, setIsExporting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const handleExport = async () => {
    setIsExporting(true);
    setErrorMessage(null);

    try {
      const { filename, markdown } = await exportReportMarkdown(sessionId);
      const blob = new Blob([markdown], { type: 'text/markdown;charset=utf-8' });
      const objectUrl = URL.createObjectURL(blob);

      try {
        const anchor = document.createElement('a');
        anchor.href = objectUrl;
        anchor.download = filename;
        document.body.appendChild(anchor);
        anchor.click();
        document.body.removeChild(anchor);
      } finally {
        URL.revokeObjectURL(objectUrl);
      }
    } catch (err) {
      setErrorMessage(
        err instanceof ApiError
          ? err.userMessage
          : 'Could not export the Markdown report. Try again shortly.',
      );
    } finally {
      setIsExporting(false);
    }
  };

  return (
    <div className="flex flex-col items-end gap-1.5">
      <Button
        variant="secondary"
        size="sm"
        onClick={() => void handleExport()}
        isLoading={isExporting}
        leftIcon={<Download className="h-3.5 w-3.5" />}
      >
        Export Markdown
      </Button>

      {errorMessage && (
        <p role="alert" className="inline-flex items-center gap-1.5 text-xs text-contradicted">
          <AlertCircle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span>{errorMessage}</span>
        </p>
      )}
    </div>
  );
}
