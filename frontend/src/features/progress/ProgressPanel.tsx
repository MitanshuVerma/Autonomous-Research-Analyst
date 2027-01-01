import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  CircleDashed,
  Clock,
  RefreshCw,
  WifiOff,
  XCircle,
} from 'lucide-react';
import { useEffect, useMemo, useRef, useState } from 'react';
import { mergeAndDedupeEvents, subscribeToSessionEvents } from '@/api/events';
import { Badge, Button } from '@/components/ui';
import type { SessionStatus, SseEventType } from '@/types/api';
import type { ProgressStreamState, SessionEventCounts, SessionEventRecord } from '@/types/events';

const EVENT_LABELS: Record<SseEventType, string> = {
  'session.created': 'Session created',
  'plan.generated': 'Plan generated',
  'plan.approved': 'Plan approved',
  'search.started': 'Search started',
  'search.completed': 'Search completed',
  'source.added': 'Source added',
  'passage.extracted': 'Passage extracted',
  'claim.extracted': 'Claim extracted',
  'claim.verified': 'Claim verified',
  'gap_search.started': 'Gap search started',
  'gap_search.completed': 'Gap search completed',
  'report.generated': 'Report generated',
  'session.completed': 'Session completed',
  'session.failed': 'Session failed',
};

const ACTIVE_STREAM_STATUSES: ReadonlySet<SessionStatus> = new Set([
  'planning',
  'searching',
  'extracting',
  'verifying',
  'gap_searching',
  'generating_report',
]);

function formatEventTime(iso: string): string {
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) return iso;
  return parsed.toLocaleTimeString(undefined, {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  });
}

function streamStatusBadge(
  streamState: ProgressStreamState,
  sessionStatus: SessionStatus,
  attempt: number,
) {
  if (sessionStatus === 'completed') {
    return (
      <Badge tone="supported" icon={<CheckCircle2 className="h-3 w-3" />}>
        Completed
      </Badge>
    );
  }
  if (sessionStatus === 'failed') {
    return (
      <Badge tone="contradicted" icon={<XCircle className="h-3 w-3" />}>
        Failed
      </Badge>
    );
  }
  if (sessionStatus === 'cancelled') {
    return (
      <Badge tone="neutral" icon={<XCircle className="h-3 w-3" />}>
        Cancelled
      </Badge>
    );
  }
  if (streamState === 'live') {
    return (
      <Badge tone="supported" icon={<Activity className="h-3 w-3" />}>
        Live stream
      </Badge>
    );
  }
  if (streamState === 'connecting') {
    return (
      <Badge tone="review" icon={<Clock className="h-3 w-3" />}>
        Connecting…
      </Badge>
    );
  }
  if (streamState === 'reconnecting') {
    return (
      <Badge tone="disputed" icon={<RefreshCw className="h-3 w-3" />}>
        Reconnecting ({attempt})…
      </Badge>
    );
  }
  if (streamState === 'error') {
    return (
      <Badge tone="contradicted" icon={<WifiOff className="h-3 w-3" />}>
        Stream disconnected
      </Badge>
    );
  }
  return (
    <Badge tone="neutral" icon={<CircleDashed className="h-3 w-3" />}>
      Waiting for approval
    </Badge>
  );
}

/**
 * Displays genuine SSE stage progress from `/api/v1/sessions/{id}/events`:
 * - Deduplicates by event ID / sequence and orders out-of-order deliveries.
 * - Shows counts ONLY when backed by real event payloads.
 * - Reconnects on disconnect and triggers REST session sync via `onSyncSession`.
 * - Never invents progress percentages.
 */
export function ProgressPanel({
  sessionId,
  sessionStatus,
  onSyncSession,
  onEventReceived,
}: {
  sessionId: string;
  sessionStatus: SessionStatus;
  onSyncSession: () => void;
  onEventReceived?: (event: SessionEventRecord) => void;
}) {
  const [events, setEvents] = useState<SessionEventRecord[]>([]);
  const [streamState, setStreamState] = useState<ProgressStreamState>('idle');
  const [reconnectAttempt, setReconnectAttempt] = useState(0);

  const onSyncRef = useRef(onSyncSession);
  const onEventRef = useRef(onEventReceived);
  onSyncRef.current = onSyncSession;
  onEventRef.current = onEventReceived;

  const shouldSubscribe = ACTIVE_STREAM_STATUSES.has(sessionStatus);

  useEffect(() => {
    setEvents([]);
    setReconnectAttempt(0);
    if (!shouldSubscribe || !sessionId) {
      setStreamState('idle');
      return;
    }

    const unsubscribe = subscribeToSessionEvents({
      sessionId,
      onEvent: (incoming) => {
        setEvents((prev) => mergeAndDedupeEvents(prev, [incoming]));
        onEventRef.current?.(incoming);
      },
      onStateChange: (nextState, attempt) => {
        setStreamState(nextState);
        setReconnectAttempt(attempt);
      },
      onReconnect: () => {
        onSyncRef.current();
      },
    });

    return () => {
      unsubscribe();
    };
  }, [sessionId, shouldSubscribe]);

  // Extract latest real counts backed by event payloads (never fabricate zeros).
  const latestCounts = useMemo<SessionEventCounts>(() => {
    const merged: SessionEventCounts = {};
    for (const ev of events) {
      if (!ev.counts) continue;
      if (typeof ev.counts.sources === 'number') merged.sources = ev.counts.sources;
      if (typeof ev.counts.passages === 'number') merged.passages = ev.counts.passages;
      if (typeof ev.counts.claims === 'number') merged.claims = ev.counts.claims;
      if (typeof ev.counts.verified_claims === 'number') {
        merged.verified_claims = ev.counts.verified_claims;
      }
    }
    return merged;
  }, [events]);

  const countEntries = [
    { label: 'Sources', value: latestCounts.sources },
    { label: 'Passages', value: latestCounts.passages },
    { label: 'Claims', value: latestCounts.claims },
    { label: 'Verified claims', value: latestCounts.verified_claims },
  ].filter((entry): entry is { label: string; value: number } => typeof entry.value === 'number');

  const partialFailures = events.filter((ev) => ev.partial_failure);
  const subQuestionIds = useMemo(() => {
    const set = new Set<string>();
    for (const ev of events) {
      if (ev.sub_question_id) set.add(ev.sub_question_id);
    }
    return Array.from(set).sort();
  }, [events]);

  const latestFailedEvent = [...events].reverse().find((ev) => ev.event_type === 'session.failed');
  const latestCompletedEvent = [...events]
    .reverse()
    .find((ev) => ev.event_type === 'session.completed');

  const effectiveStatus: SessionStatus = latestFailedEvent
    ? 'failed'
    : latestCompletedEvent
      ? 'completed'
      : sessionStatus;

  return (
    <section
      aria-labelledby="live-progress-heading"
      className="veritas-card-surface rounded-[6px] border border-border-subtle bg-surface/85 backdrop-blur-sm"
    >
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/[0.08] px-4 py-3.5 sm:px-5">
        <div className="flex flex-wrap items-center gap-2.5">
          <h3 id="live-progress-heading" className="font-serif text-base font-medium text-ink">
            Research progress
          </h3>
          {streamStatusBadge(streamState, effectiveStatus, reconnectAttempt)}
        </div>

        <Button
          variant="ghost"
          size="sm"
          onClick={onSyncSession}
          leftIcon={<RefreshCw className="h-3.5 w-3.5" />}
        >
          Sync state
        </Button>
      </div>

      <div className="space-y-4 px-4 py-4 sm:px-5">
        {effectiveStatus === 'completed' && (
          <p className="flex items-start gap-2 rounded-[4px] border border-supported-border bg-supported-bg px-3 py-2 text-xs text-supported">
            <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            <span>
              Research workflow completed. Review collected sources, claims, and the final report
              using the tabs above.
            </span>
          </p>
        )}

        {effectiveStatus === 'failed' && (
          <div
            role="alert"
            className="flex items-start gap-2 rounded-[4px] border border-contradicted-border bg-contradicted-bg px-3 py-2.5 text-xs text-contradicted"
          >
            <XCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            <div className="space-y-1">
              <p className="font-medium">Research session failed</p>
              <p className="text-ink-secondary">
                {latestFailedEvent?.error_message ||
                  latestFailedEvent?.message ||
                  'One or more required stages failed. Sync state or start a new session to retry.'}
              </p>
            </div>
          </div>
        )}

        {effectiveStatus === 'cancelled' && (
          <p className="flex items-start gap-2 rounded-[4px] border border-white/[0.1] bg-paper/60 px-3 py-2 text-xs text-ink-secondary">
            <XCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-ink-muted" aria-hidden="true" />
            <span>This research session was cancelled before completion.</span>
          </p>
        )}

        {streamState === 'reconnecting' && (
          <p
            role="status"
            className="flex items-start gap-2 rounded-[4px] border border-disputed-border bg-disputed-bg px-3 py-2 text-xs text-disputed"
          >
            <RefreshCw className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            <span>
              Live event stream disconnected. Reloading session state and attempting to reconnect…
            </span>
          </p>
        )}

        {streamState === 'error' && (
          <p
            role="alert"
            className="flex items-start gap-2 rounded-[4px] border border-contradicted-border bg-contradicted-bg px-3 py-2 text-xs text-contradicted"
          >
            <WifiOff className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            <span>
              Could not keep the live event stream connected. Use Sync state to reload the latest
              persisted session status.
            </span>
          </p>
        )}

        {partialFailures.length > 0 && (
          <div
            role="alert"
            className="space-y-1 rounded-[4px] border border-disputed-border bg-disputed-bg px-3 py-2.5 text-xs text-disputed"
          >
            <p className="flex items-center gap-1.5 font-medium">
              <AlertTriangle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
              <span>
                Partial provider failure ({partialFailures.length}{' '}
                {partialFailures.length === 1 ? 'event' : 'events'})
              </span>
            </p>
            <p className="text-ink-secondary">
              Other stages continue safely with available sources. Review affected providers below
              or retry later if needed.
            </p>
          </div>
        )}

        {countEntries.length > 0 && (
          <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            {countEntries.map((entry) => (
              <div
                key={entry.label}
                className="rounded-[4px] border border-white/[0.08] bg-paper/65 px-3 py-2.5"
              >
                <dt className="text-[11px] text-ink-muted">{entry.label}</dt>
                <dd className="mt-0.5 font-mono text-lg font-medium text-ink tabular-nums">
                  {entry.value}
                </dd>
              </div>
            ))}
          </dl>
        )}

        {subQuestionIds.length > 0 && (
          <div className="flex flex-wrap items-center gap-1.5 text-xs text-ink-muted">
            <span>Active sub-questions:</span>
            {subQuestionIds.map((sqId) => (
              <span
                key={sqId}
                className="rounded-[3px] border border-white/10 bg-white/[0.04] px-1.5 py-0.5 font-mono text-[11px] text-ink-secondary"
              >
                {sqId}
              </span>
            ))}
          </div>
        )}

        {events.length === 0 ? (
          <p className="text-xs leading-relaxed text-ink-muted">
            {shouldSubscribe
              ? 'Listening for verified backend stage events. No progress percentages are estimated before events arrive.'
              : 'Live progress streaming begins after you approve the research plan.'}
          </p>
        ) : (
          <ol
            className="divide-y divide-white/[0.07] rounded-[6px] border border-white/[0.08] bg-paper/55"
            aria-label="Progress events"
          >
            {events.map((ev) => (
              <li
                key={ev.id}
                className="flex flex-col gap-1.5 px-3.5 py-2.5 sm:flex-row sm:items-start sm:justify-between"
              >
                <div className="min-w-0 space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-xs font-medium text-ink">
                      {EVENT_LABELS[ev.event_type]}
                    </span>
                    <span className="font-mono text-[11px] text-ink-muted">{ev.event_type}</span>
                    {ev.sub_question_id && (
                      <span className="rounded-[3px] border border-white/10 bg-white/[0.04] px-1.5 py-0.5 font-mono text-[10px] text-ink-muted">
                        {ev.sub_question_id}
                      </span>
                    )}
                    {ev.provider && (
                      <Badge tone={ev.partial_failure ? 'disputed' : 'neutral'}>
                        <span className="font-mono text-[10px]">{ev.provider}</span>
                      </Badge>
                    )}
                    {ev.partial_failure && (
                      <Badge tone="disputed" icon={<AlertTriangle className="h-3 w-3" />}>
                        Partial failure
                      </Badge>
                    )}
                  </div>
                  {ev.message && (
                    <p className="text-xs leading-relaxed text-ink-secondary">{ev.message}</p>
                  )}
                  {ev.error_message && <p className="text-xs text-disputed">{ev.error_message}</p>}
                </div>

                <div className="flex shrink-0 items-center gap-2 font-mono text-[11px] text-ink-muted tabular-nums">
                  {typeof ev.sequence === 'number' && <span>#{ev.sequence}</span>}
                  <span>{formatEventTime(ev.timestamp)}</span>
                </div>
              </li>
            ))}
          </ol>
        )}
      </div>
    </section>
  );
}
