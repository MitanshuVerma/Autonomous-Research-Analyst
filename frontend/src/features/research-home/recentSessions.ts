/**
 * Lightweight local bookmarks for recently opened session IDs.
 * Supports pinning, removing, and instant sidebar sync via a custom window event.
 * Does NOT cache fabricated statuses — opening any link always fetches live state from the API.
 */

const RECENT_SESSIONS_KEY = 'veritas.recent_sessions.v1';
const MAX_RECENT_ITEMS = 25;

export const RECENT_SESSIONS_EVENT = 'veritas:recent-sessions-updated';

export interface RecentSessionRef {
  id: string;
  research_question: string;
  created_at: string;
  pinned?: boolean;
}

function notifyListeners(): void {
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new CustomEvent(RECENT_SESSIONS_EVENT));
  }
}

function saveRecentSessions(items: RecentSessionRef[]): void {
  try {
    window.localStorage.setItem(RECENT_SESSIONS_KEY, JSON.stringify(items));
  } catch {
    // Ignore storage quota issues.
  }
  notifyListeners();
}

export function loadRecentSessions(): RecentSessionRef[] {
  try {
    const raw = window.localStorage.getItem(RECENT_SESSIONS_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw) as unknown;
    if (!Array.isArray(parsed)) return [];
    return parsed.filter(
      (item): item is RecentSessionRef =>
        typeof item === 'object' &&
        item !== null &&
        typeof (item as RecentSessionRef).id === 'string' &&
        typeof (item as RecentSessionRef).research_question === 'string' &&
        typeof (item as RecentSessionRef).created_at === 'string',
    );
  } catch {
    return [];
  }
}

export function recordRecentSession(entry: Omit<RecentSessionRef, 'pinned'>): RecentSessionRef[] {
  const existing = loadRecentSessions();
  const previous = existing.find((item) => item.id === entry.id);
  const rest = existing.filter((item) => item.id !== entry.id);
  const next: RecentSessionRef[] = [{ ...entry, pinned: previous?.pinned ?? false }, ...rest].slice(
    0,
    MAX_RECENT_ITEMS,
  );
  saveRecentSessions(next);
  return next;
}

export function togglePinRecentSession(sessionId: string): RecentSessionRef[] {
  const next = loadRecentSessions().map((item) =>
    item.id === sessionId ? { ...item, pinned: !item.pinned } : item,
  );
  saveRecentSessions(next);
  return next;
}

export function removeRecentSession(sessionId: string): RecentSessionRef[] {
  const next = loadRecentSessions().filter((item) => item.id !== sessionId);
  saveRecentSessions(next);
  return next;
}
