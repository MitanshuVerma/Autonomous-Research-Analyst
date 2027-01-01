import { act, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { mergeAndDedupeEvents } from '@/api/events';
import type { SessionEventRecord } from '@/types/events';
import { ProgressPanel } from './ProgressPanel';

type Listener = (event: MessageEvent) => void;

class FakeEventSource {
  static instances: FakeEventSource[] = [];
  url: string;
  onopen: (() => void) | null = null;
  onmessage: ((event: MessageEvent) => void) | null = null;
  onerror: (() => void) | null = null;
  listeners: Record<string, Listener[]> = {};
  closed = false;

  constructor(url: string) {
    this.url = url;
    FakeEventSource.instances.push(this);
  }

  addEventListener(type: string, cb: Listener) {
    this.listeners[type] = this.listeners[type] ?? [];
    this.listeners[type].push(cb);
  }

  close() {
    this.closed = true;
  }

  emitOpen() {
    this.onopen?.();
  }

  emitNamed(eventType: string, payload: Record<string, unknown>, lastEventId = '') {
    const evt = new MessageEvent(eventType, {
      data: JSON.stringify(payload),
      lastEventId,
    });
    for (const cb of this.listeners[eventType] ?? []) {
      cb(evt);
    }
  }

  emitError() {
    this.onerror?.();
  }
}

describe('ProgressPanel & SSE event handling (Phase 10)', () => {
  beforeEach(() => {
    FakeEventSource.instances = [];
    vi.useFakeTimers();
    vi.stubGlobal('EventSource', FakeEventSource);
  });

  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it('deduplicates duplicate events and orders out-of-order deliveries chronologically', () => {
    const e1: SessionEventRecord = {
      id: 'evt-1',
      sequence: 1,
      event_type: 'plan.approved',
      timestamp: '2026-12-31T14:00:01.000Z',
    };
    const e2: SessionEventRecord = {
      id: 'evt-2',
      sequence: 2,
      event_type: 'search.started',
      timestamp: '2026-12-31T14:00:02.000Z',
    };
    const dupById: SessionEventRecord = { ...e2 };
    const dupBySeq: SessionEventRecord = {
      id: 'evt-2-copy',
      sequence: 2,
      event_type: 'search.started',
      timestamp: '2026-12-31T14:00:03.000Z',
    };

    const merged = mergeAndDedupeEvents([e2], [dupById, dupBySeq, e1]);
    expect(merged.map((e) => e.id)).toEqual(['evt-1', 'evt-2']);
  });

  it('streams normal stage events with real counts and never invents progress percentages', () => {
    const onSync = vi.fn();
    render(<ProgressPanel sessionId="sess-1" sessionStatus="searching" onSyncSession={onSync} />);

    const es = FakeEventSource.instances[0]!;
    act(() => {
      es.emitOpen();
      es.emitNamed('search.started', {
        id: 'ev-1',
        sequence: 1,
        event_type: 'search.started',
        sub_question_id: 'sq_01',
        provider: 'arxiv',
        timestamp: '2026-12-31T14:00:01.000Z',
        message: 'Searching arXiv.',
      });
      es.emitNamed('source.added', {
        id: 'ev-2',
        sequence: 2,
        event_type: 'source.added',
        timestamp: '2026-12-31T14:00:02.000Z',
        counts: { sources: 4, passages: 9 },
      });
    });

    expect(screen.getByText('Live stream')).toBeInTheDocument();
    expect(screen.getByText('Search started')).toBeInTheDocument();
    expect(screen.getByText('Source added')).toBeInTheDocument();
    expect(screen.getAllByText('sq_01').length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText('4')).toBeInTheDocument();
    expect(screen.getByText('9')).toBeInTheDocument();
    expect(screen.queryByText(/%/)).not.toBeInTheDocument();
  });

  it('displays partial provider failure without hiding completed stages', () => {
    render(<ProgressPanel sessionId="sess-1" sessionStatus="searching" onSyncSession={vi.fn()} />);

    const es = FakeEventSource.instances[0]!;
    act(() => {
      es.emitOpen();
      es.emitNamed('search.completed', {
        id: 'ev-ok',
        sequence: 1,
        event_type: 'search.completed',
        provider: 'arxiv',
        timestamp: '2026-12-31T14:00:01.000Z',
        message: 'arXiv completed.',
      });
      es.emitNamed('search.completed', {
        id: 'ev-fail',
        sequence: 2,
        event_type: 'search.completed',
        provider: 'semantic_scholar',
        status: 'rate_limited',
        error_code: 'RATE_LIMIT',
        error_message: 'Rate limit exceeded.',
        timestamp: '2026-12-31T14:00:02.000Z',
      });
    });

    expect(screen.getByText('Partial provider failure (1 event)')).toBeInTheDocument();
    expect(screen.getByText('arXiv completed.')).toBeInTheDocument();
    expect(screen.getByText('Rate limit exceeded.')).toBeInTheDocument();
  });

  it('reconnects after disconnect, reloads session via REST, and sends last_event_id', () => {
    const onSync = vi.fn();
    render(<ProgressPanel sessionId="sess-1" sessionStatus="searching" onSyncSession={onSync} />);

    const es1 = FakeEventSource.instances[0]!;
    act(() => {
      es1.emitOpen();
      es1.emitNamed('source.added', {
        id: 'ev-last',
        sequence: 1,
        event_type: 'source.added',
        timestamp: '2026-12-31T14:00:01.000Z',
      });
      es1.emitError();
    });

    expect(es1.closed).toBe(true);
    expect(onSync).toHaveBeenCalledTimes(1);
    expect(screen.getByText(/Reconnecting \(1\)/i)).toBeInTheDocument();

    act(() => {
      vi.advanceTimersByTime(1600);
    });

    const es2 = FakeEventSource.instances[1]!;
    expect(es2.url).toContain('last_event_id=ev-last');
  });

  it('closes stream cleanly on session.completed and session.failed events', () => {
    const { unmount } = render(
      <ProgressPanel
        sessionId="sess-complete"
        sessionStatus="generating_report"
        onSyncSession={vi.fn()}
      />,
    );

    const esComplete = FakeEventSource.instances[0]!;
    act(() => {
      esComplete.emitOpen();
      esComplete.emitNamed('session.completed', {
        id: 'ev-done',
        sequence: 10,
        event_type: 'session.completed',
        timestamp: '2026-12-31T14:05:00.000Z',
      });
    });

    expect(esComplete.closed).toBe(true);
    expect(screen.getByText('Completed')).toBeInTheDocument();
    unmount();

    render(
      <ProgressPanel sessionId="sess-fail" sessionStatus="verifying" onSyncSession={vi.fn()} />,
    );

    const esFail = FakeEventSource.instances[1]!;
    act(() => {
      esFail.emitOpen();
      esFail.emitNamed('session.failed', {
        id: 'ev-failed',
        sequence: 4,
        event_type: 'session.failed',
        error_message: 'Verifier crashed.',
        timestamp: '2026-12-31T14:06:00.000Z',
      });
    });

    expect(esFail.closed).toBe(true);
    expect(screen.getByText('Research session failed')).toBeInTheDocument();
    expect(screen.getAllByText('Verifier crashed.').length).toBeGreaterThanOrEqual(1);
  });
});
