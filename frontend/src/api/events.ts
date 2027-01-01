import { SSE_EVENT_TYPES, type SseEventType } from '@/types/api';
import type { ProgressStreamState, SessionEventCounts, SessionEventRecord } from '@/types/events';
import { getApiBaseUrl, isMockApiEnabled } from './config';

const VALID_EVENT_TYPES: ReadonlySet<string> = new Set(SSE_EVENT_TYPES);
const TERMINAL_EVENT_TYPES: ReadonlySet<SseEventType> = new Set([
  'session.completed',
  'session.failed',
]);

export function isTerminalEventType(eventType: SseEventType): boolean {
  return TERMINAL_EVENT_TYPES.has(eventType);
}

export function buildSessionEventsUrl(sessionId: string, lastEventId?: string | null): string {
  const base = `${getApiBaseUrl()}/api/v1/sessions/${encodeURIComponent(sessionId)}/events`;
  if (!lastEventId) return base;
  return `${base}?last_event_id=${encodeURIComponent(lastEventId)}`;
}

/**
 * Merges incoming SSE events into an existing list:
 * - Deduplicates by stable event `id`, and by numeric `sequence` when both events carry one.
 * - Sorts deterministically by `sequence` ascending (falling back to timestamp ascending),
 *   so out-of-order deliveries always render in true chronological order.
 */
export function mergeAndDedupeEvents(
  existing: SessionEventRecord[],
  incoming: SessionEventRecord[],
): SessionEventRecord[] {
  const byId = new Map<string, SessionEventRecord>();
  const seenSequences = new Set<number>();

  for (const ev of existing) {
    byId.set(ev.id, ev);
    if (typeof ev.sequence === 'number') {
      seenSequences.add(ev.sequence);
    }
  }

  for (const ev of incoming) {
    if (byId.has(ev.id)) continue;
    if (typeof ev.sequence === 'number' && seenSequences.has(ev.sequence)) continue;
    byId.set(ev.id, ev);
    if (typeof ev.sequence === 'number') {
      seenSequences.add(ev.sequence);
    }
  }

  return Array.from(byId.values()).sort((a, b) => {
    const seqA = typeof a.sequence === 'number' ? a.sequence : null;
    const seqB = typeof b.sequence === 'number' ? b.sequence : null;
    if (seqA !== null && seqB !== null && seqA !== seqB) {
      return seqA - seqB;
    }
    const timeA = Date.parse(a.timestamp) || 0;
    const timeB = Date.parse(b.timestamp) || 0;
    if (timeA !== timeB) {
      return timeA - timeB;
    }
    return a.id.localeCompare(b.id);
  });
}

function asOptionalNumber(value: unknown): number | null {
  return typeof value === 'number' && Number.isFinite(value) ? value : null;
}

function asOptionalString(value: unknown): string | null {
  return typeof value === 'string' && value.length > 0 ? value : null;
}

function extractCounts(obj: Record<string, unknown>): SessionEventCounts | null {
  const nested =
    obj.counts && typeof obj.counts === 'object' ? (obj.counts as Record<string, unknown>) : obj;

  const sources = asOptionalNumber(nested.sources ?? nested.source_count);
  const passages = asOptionalNumber(nested.passages ?? nested.passage_count);
  const claims = asOptionalNumber(nested.claims ?? nested.claim_count);
  const verified_claims = asOptionalNumber(nested.verified_claims ?? nested.verified_claim_count);

  if (sources === null && passages === null && claims === null && verified_claims === null) {
    return null;
  }

  return { sources, passages, claims, verified_claims };
}

export function parseSseEventPayload(
  rawData: string,
  fallbackType?: string,
  fallbackId?: string,
): SessionEventRecord | null {
  let parsed: Record<string, unknown>;
  try {
    const value = JSON.parse(rawData) as unknown;
    if (!value || typeof value !== 'object') return null;
    parsed = value as Record<string, unknown>;
  } catch {
    return null;
  }

  const candidateType = asOptionalString(parsed.event_type ?? parsed.type) ?? fallbackType ?? '';
  if (!VALID_EVENT_TYPES.has(candidateType)) {
    return null;
  }

  const sequence = asOptionalNumber(parsed.sequence ?? parsed.seq);
  const id =
    asOptionalString(parsed.id ?? parsed.event_id) ??
    (fallbackId && fallbackId.length > 0 ? fallbackId : null) ??
    (sequence !== null ? `${candidateType}-${sequence}` : `${candidateType}-${Date.now()}`);

  const timestamp =
    asOptionalString(parsed.timestamp ?? parsed.created_at) ?? new Date().toISOString();
  const errorCode = asOptionalString(parsed.error_code);
  const errorMessage = asOptionalString(parsed.error_message);
  const partialFailure =
    Boolean(parsed.partial_failure) ||
    parsed.status === 'failed' ||
    parsed.status === 'rate_limited' ||
    (candidateType !== 'session.failed' && (Boolean(errorCode) || Boolean(errorMessage)));

  return {
    id,
    sequence,
    event_type: candidateType as SseEventType,
    timestamp,
    message: asOptionalString(parsed.message),
    sub_question_id: asOptionalString(parsed.sub_question_id),
    provider: asOptionalString(parsed.provider),
    counts: extractCounts(parsed),
    error_code: errorCode,
    error_message: errorMessage,
    partial_failure: partialFailure,
    payload: parsed,
  };
}

export interface SubscribeSessionEventsOptions {
  sessionId: string;
  initialLastEventId?: string | null;
  maxReconnectAttempts?: number;
  reconnectDelayMs?: number;
  onEvent: (event: SessionEventRecord) => void;
  onStateChange: (state: ProgressStreamState, attempt: number) => void;
  onReconnect?: (lastEventId: string | null) => void;
}

/**
 * Opens an EventSource subscription to `/api/v1/sessions/{sessionId}/events`.
 * - Listens to both default `message` events and all 14 named SSE event listeners.
 * - Reconnects on disconnect with bounded exponential backoff, passing `last_event_id`
 *   and invoking `onReconnect` so the UI reloads authoritative REST session state.
 * - Stops immediately upon terminal events (`session.completed`, `session.failed`) or cleanup.
 */
export function subscribeToSessionEvents({
  sessionId,
  initialLastEventId = null,
  maxReconnectAttempts = 5,
  reconnectDelayMs = 1500,
  onEvent,
  onStateChange,
  onReconnect,
}: SubscribeSessionEventsOptions): () => void {
  if (isMockApiEnabled()) {
    return subscribeMockEvents(sessionId, onEvent, onStateChange);
  }

  let closedByCaller = false;
  let reachedTerminal = false;
  let lastEventId = initialLastEventId;
  let reconnectAttempt = 0;
  let activeSource: EventSource | null = null;
  let retryTimer: ReturnType<typeof setTimeout> | null = null;

  const cleanupSource = () => {
    if (activeSource) {
      activeSource.close();
      activeSource = null;
    }
  };

  const handleIncoming = (event: MessageEvent, explicitType?: string) => {
    if (closedByCaller || reachedTerminal) return;
    const raw = typeof event.data === 'string' ? event.data : '';
    const record = parseSseEventPayload(raw, explicitType, event.lastEventId || undefined);
    if (!record) return;

    lastEventId = record.id;
    onEvent(record);

    if (isTerminalEventType(record.event_type)) {
      reachedTerminal = true;
      cleanupSource();
      onStateChange('closed', reconnectAttempt);
    }
  };

  const connect = (isReconnect: boolean) => {
    if (closedByCaller || reachedTerminal) return;

    if (typeof EventSource === 'undefined') {
      onStateChange('error', reconnectAttempt);
      return;
    }

    onStateChange(isReconnect ? 'reconnecting' : 'connecting', reconnectAttempt);
    const url = buildSessionEventsUrl(sessionId, lastEventId);
    const source = new EventSource(url);
    activeSource = source;

    source.onopen = () => {
      if (closedByCaller || reachedTerminal) return;
      const wasReconnect = reconnectAttempt > 0;
      reconnectAttempt = 0;
      onStateChange('live', 0);
      if (wasReconnect && onReconnect) {
        onReconnect(lastEventId);
      }
    };

    source.onmessage = (event) => handleIncoming(event);

    for (const eventType of SSE_EVENT_TYPES) {
      source.addEventListener(eventType, (event) => {
        handleIncoming(event as MessageEvent, eventType);
      });
    }

    source.onerror = () => {
      if (closedByCaller || reachedTerminal) return;
      cleanupSource();

      if (reconnectAttempt >= maxReconnectAttempts) {
        onStateChange('error', reconnectAttempt);
        return;
      }

      reconnectAttempt += 1;
      onStateChange('reconnecting', reconnectAttempt);
      if (onReconnect) {
        onReconnect(lastEventId);
      }

      const delay = reconnectDelayMs * Math.min(reconnectAttempt, 4);
      retryTimer = setTimeout(() => {
        connect(true);
      }, delay);
    };
  };

  connect(false);

  return () => {
    closedByCaller = true;
    if (retryTimer) {
      clearTimeout(retryTimer);
      retryTimer = null;
    }
    cleanupSource();
  };
}

function subscribeMockEvents(
  sessionId: string,
  onEvent: (event: SessionEventRecord) => void,
  onStateChange: (state: ProgressStreamState, attempt: number) => void,
): () => void {
  onStateChange('live', 0);
  const timers: ReturnType<typeof setTimeout>[] = [];
  const baseTime = Date.now();

  const sample: SessionEventRecord[] = [
    {
      id: `mock-${sessionId}-1`,
      sequence: 1,
      event_type: 'plan.approved',
      timestamp: new Date(baseTime).toISOString(),
      message: 'Research plan approved. Beginning bounded source discovery (mock stream).',
    },
    {
      id: `mock-${sessionId}-2`,
      sequence: 2,
      event_type: 'search.started',
      timestamp: new Date(baseTime + 300).toISOString(),
      sub_question_id: 'sq_01',
      provider: 'arxiv',
      message: 'Searching arXiv for dynamic knowledge update comparisons.',
    },
    {
      id: `mock-${sessionId}-3`,
      sequence: 3,
      event_type: 'search.completed',
      timestamp: new Date(baseTime + 900).toISOString(),
      sub_question_id: 'sq_02',
      provider: 'semantic_scholar',
      error_code: 'RATE_LIMIT',
      error_message: 'Semantic Scholar rate limit hit; continuing with available providers.',
      partial_failure: true,
    },
    {
      id: `mock-${sessionId}-4`,
      sequence: 4,
      event_type: 'source.added',
      timestamp: new Date(baseTime + 1400).toISOString(),
      sub_question_id: 'sq_01',
      provider: 'arxiv',
      counts: { sources: 3, passages: 4 },
      message: 'Stored 3 deduplicated sources with 4 extracted passages.',
    },
    {
      id: `mock-${sessionId}-5`,
      sequence: 5,
      event_type: 'claim.verified',
      timestamp: new Date(baseTime + 2000).toISOString(),
      sub_question_id: 'sq_02',
      counts: { sources: 3, passages: 4, claims: 5, verified_claims: 4 },
      message: 'Verified claims against stored source passages (1 awaiting verification).',
    },
  ];

  sample.forEach((ev, idx) => {
    timers.push(
      setTimeout(() => {
        onEvent(ev);
      }, idx * 550),
    );
  });

  return () => {
    timers.forEach(clearTimeout);
  };
}
