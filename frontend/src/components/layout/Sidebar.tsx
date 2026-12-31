import {
  CircleAlert,
  FileText,
  Library,
  Loader2,
  PanelLeft,
  PanelLeftClose,
  Pin,
  PinOff,
  Search,
  SquarePen,
  Trash2,
  X,
} from 'lucide-react';
import { AnimatePresence, motion } from 'motion/react';
import { useEffect, useMemo, useRef, useState } from 'react';
import { Link, NavLink, useLocation } from 'react-router-dom';
import { isMockApiEnabled } from '@/api/config';
import { useHealthQuery } from '@/api/useHealthQuery';
import {
  loadRecentSessions,
  RECENT_SESSIONS_EVENT,
  removeRecentSession,
  togglePinRecentSession,
  type RecentSessionRef,
} from '@/features/research-home/recentSessions';
import { cn } from '@/lib/cn';
import { EASE_DRAWER, EASE_OUT } from '@/lib/motion';

function SidebarApiStatus({ compact = false }: { compact?: boolean }) {
  const mockMode = isMockApiEnabled();
  const healthQuery = useHealthQuery();

  if (mockMode) {
    return (
      <div
        title="Demo / Mock Mode is active"
        className={cn(
          'flex items-center gap-2 text-[11px] font-medium text-disputed',
          compact && 'justify-center',
        )}
      >
        <span className="h-2 w-2 shrink-0 rounded-full bg-disputed" aria-hidden="true" />
        {!compact && <span>Mock API active</span>}
      </div>
    );
  }

  if (healthQuery.isPending) {
    return (
      <div
        title="Checking backend connection"
        className={cn(
          'flex items-center gap-2 text-[11px] text-ink-muted',
          compact && 'justify-center',
        )}
      >
        <Loader2 className="h-3 w-3 shrink-0 animate-spin" aria-hidden="true" />
        {!compact && <span>Connecting…</span>}
      </div>
    );
  }

  if (healthQuery.isError) {
    return (
      <button
        type="button"
        onClick={() => void healthQuery.refetch()}
        title="Backend unavailable — click to retry"
        aria-label="API offline. Retry connection"
        className={cn(
          'flex w-full cursor-pointer items-center gap-2 rounded-[4px] px-1 py-1 text-[11px] font-medium text-contradicted transition-colors duration-150 hover:bg-white/[0.06]',
          compact && 'justify-center',
        )}
      >
        <CircleAlert className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        {!compact && <span>API offline · Retry</span>}
      </button>
    );
  }

  return (
    <div
      title="Backend API ready"
      className={cn(
        'flex items-center gap-2 text-[11px] font-medium text-supported',
        compact && 'justify-center',
      )}
    >
      <span className="relative flex h-2 w-2 shrink-0" aria-hidden="true">
        <span className="veritas-beacon absolute inline-flex h-full w-full rounded-full bg-supported" />
        <span className="relative inline-flex h-2 w-2 rounded-full bg-supported" />
      </span>
      {!compact && <span>API ready</span>}
    </div>
  );
}

function SessionRow({
  item,
  isActive,
  onNavigate,
  onTogglePin,
  onRemove,
}: {
  item: RecentSessionRef;
  isActive: boolean;
  onNavigate?: () => void;
  onTogglePin: (id: string) => void;
  onRemove: (id: string) => void;
}) {
  return (
    <li className="group relative flex items-center">
      <Link
        to={`/sessions/${encodeURIComponent(item.id)}`}
        onClick={onNavigate}
        title={item.research_question}
        className={cn(
          'flex min-w-0 flex-1 items-center gap-2 rounded-[4px] px-2.5 py-2 pr-14 text-[0.8125rem] leading-snug no-underline transition-colors duration-150',
          isActive
            ? 'bg-white/[0.1] font-medium text-ink'
            : 'text-ink-secondary hover:bg-white/[0.05] hover:text-ink',
        )}
      >
        <span className="truncate">{item.research_question}</span>
      </Link>

      <div className="pointer-events-none absolute right-1.5 flex items-center gap-0.5 opacity-0 transition-opacity duration-150 group-focus-within:pointer-events-auto group-focus-within:opacity-100 group-hover:pointer-events-auto group-hover:opacity-100">
        <button
          type="button"
          onClick={(event) => {
            event.stopPropagation();
            onTogglePin(item.id);
          }}
          aria-label={item.pinned ? 'Unpin research session' : 'Pin research session'}
          title={item.pinned ? 'Unpin' : 'Pin'}
          className="inline-flex h-6 w-6 cursor-pointer items-center justify-center rounded-[4px] text-ink-muted hover:bg-white/[0.1] hover:text-ink"
        >
          {item.pinned ? (
            <PinOff className="h-3 w-3" aria-hidden="true" />
          ) : (
            <Pin className="h-3 w-3" aria-hidden="true" />
          )}
        </button>
        <button
          type="button"
          onClick={(event) => {
            event.stopPropagation();
            onRemove(item.id);
          }}
          aria-label="Remove session bookmark"
          title="Remove bookmark"
          className="inline-flex h-6 w-6 cursor-pointer items-center justify-center rounded-[4px] text-ink-muted hover:bg-contradicted-bg hover:text-contradicted"
        >
          <Trash2 className="h-3 w-3" aria-hidden="true" />
        </button>
      </div>
    </li>
  );
}

export function Sidebar({
  open,
  onToggle,
  mobileOpen,
  onCloseMobile,
  hideBrand = false,
}: {
  open: boolean;
  onToggle: () => void;
  mobileOpen: boolean;
  onCloseMobile: () => void;
  hideBrand?: boolean;
}) {
  const location = useLocation();
  const [sessions, setSessions] = useState<RecentSessionRef[]>(() => loadRecentSessions());
  const [searchOpen, setSearchOpen] = useState(false);
  const [query, setQuery] = useState('');
  const searchInputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    const sync = () => setSessions(loadRecentSessions());
    window.addEventListener(RECENT_SESSIONS_EVENT, sync);
    window.addEventListener('storage', sync);
    return () => {
      window.removeEventListener(RECENT_SESSIONS_EVENT, sync);
      window.removeEventListener('storage', sync);
    };
  }, []);

  useEffect(() => {
    if (searchOpen && (open || mobileOpen)) {
      searchInputRef.current?.focus();
    }
  }, [searchOpen, open, mobileOpen]);

  const activeSessionId = useMemo(() => {
    const match = location.pathname.match(/^\/sessions\/([^/]+)/);
    return match?.[1] ? decodeURIComponent(match[1]) : null;
  }, [location.pathname]);

  const filtered = useMemo(() => {
    const term = query.trim().toLowerCase();
    if (!term) return sessions;
    return sessions.filter((item) => item.research_question.toLowerCase().includes(term));
  }, [sessions, query]);

  const pinned = filtered.filter((item) => item.pinned);
  const unpinned = filtered.filter((item) => !item.pinned);

  const openAndSearch = () => {
    if (!open) onToggle();
    setSearchOpen(true);
  };

  const renderExpandedContent = (onNavigate?: () => void, isMobile = false) => (
    <div
      className={cn(
        'flex h-full w-[268px] flex-col',
        isMobile ? 'bg-[#060709]/85 backdrop-blur-2xl' : 'bg-transparent',
      )}
    >
      {/* Header row */}
      <div className="flex h-14 shrink-0 items-center justify-between gap-2 px-3.5">
        <Link
          to="/"
          onClick={onNavigate}
          className={cn(
            'font-serif text-[1.0625rem] font-medium tracking-[-0.015em] text-ink no-underline transition-opacity duration-150',
            hideBrand && !isMobile ? 'pointer-events-none opacity-0' : 'opacity-100',
          )}
        >
          Veritas Research
        </Link>

        <div className="flex items-center gap-0.5">
          <button
            type="button"
            onClick={() => setSearchOpen((prev) => !prev)}
            aria-label="Search past researches"
            title="Search past researches"
            className="inline-flex h-8 w-8 cursor-pointer items-center justify-center rounded-[4px] text-ink-secondary transition-colors duration-150 hover:bg-white/[0.07] hover:text-ink"
          >
            <Search className="h-4 w-4" aria-hidden="true" />
          </button>

          <button
            type="button"
            onClick={isMobile ? onCloseMobile : onToggle}
            aria-label="Close sidebar"
            title="Close sidebar"
            className="inline-flex h-8 w-8 cursor-pointer items-center justify-center rounded-[4px] text-ink-secondary transition-colors duration-150 hover:bg-white/[0.07] hover:text-ink"
          >
            {isMobile ? (
              <X className="h-4 w-4" aria-hidden="true" />
            ) : (
              <PanelLeftClose className="h-4 w-4" aria-hidden="true" />
            )}
          </button>
        </div>
      </div>

      {/* Primary actions */}
      <div className="space-y-1 px-2.5 pb-3">
        <NavLink
          to="/"
          end
          onClick={onNavigate}
          className={({ isActive }) =>
            cn(
              'flex min-h-9 items-center gap-2.5 rounded-[5px] border px-2.5 py-1.5 text-sm font-medium no-underline transition-colors duration-150',
              isActive
                ? 'border-white/15 bg-white/[0.09] text-ink'
                : 'border-white/10 bg-white/[0.04] text-ink hover:bg-white/[0.08]',
            )
          }
        >
          <SquarePen className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>New research</span>
        </NavLink>

        <NavLink
          to="/design-system"
          onClick={onNavigate}
          className={({ isActive }) =>
            cn(
              'flex min-h-9 items-center gap-2.5 rounded-[5px] px-2.5 py-1.5 text-sm no-underline transition-colors duration-150',
              isActive
                ? 'bg-white/[0.08] font-medium text-ink'
                : 'text-ink-secondary hover:bg-white/[0.05] hover:text-ink',
            )
          }
        >
          <Library className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>UI components</span>
        </NavLink>
      </div>

      {/* Inline filter box */}
      <AnimatePresence initial={false}>
        {searchOpen && (
          <motion.div
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: 'auto' }}
            exit={{ opacity: 0, height: 0 }}
            transition={{ duration: 0.18, ease: EASE_OUT }}
            className="overflow-hidden px-2.5"
          >
            <div className="relative pb-3">
              <Search
                className="pointer-events-none absolute top-2.5 left-2.5 h-3.5 w-3.5 text-ink-muted"
                aria-hidden="true"
              />
              <input
                ref={searchInputRef}
                type="search"
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                placeholder="Filter sessions…"
                aria-label="Filter past research sessions"
                className="w-full rounded-[4px] border border-border-strong bg-surface-muted py-1.5 pr-7 pl-8 text-xs text-ink placeholder:text-ink-muted focus-visible:border-accent"
              />
              {query && (
                <button
                  type="button"
                  onClick={() => setQuery('')}
                  aria-label="Clear filter"
                  className="absolute top-1.5 right-1.5 inline-flex h-5 w-5 cursor-pointer items-center justify-center rounded-[3px] text-ink-muted hover:text-ink"
                >
                  <X className="h-3 w-3" aria-hidden="true" />
                </button>
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Scrollable research history */}
      <nav aria-label="Past research sessions" className="flex-1 overflow-y-auto px-2.5 pb-4">
        {pinned.length > 0 && (
          <div className="mb-5">
            <h2 className="mb-1.5 px-2.5 text-[11px] font-medium tracking-wide text-ink-muted uppercase">
              Pinned
            </h2>
            <ul className="space-y-0.5">
              {pinned.map((item) => (
                <SessionRow
                  key={item.id}
                  item={item}
                  isActive={activeSessionId === item.id}
                  onNavigate={onNavigate}
                  onTogglePin={(id) => setSessions(togglePinRecentSession(id))}
                  onRemove={(id) => setSessions(removeRecentSession(id))}
                />
              ))}
            </ul>
          </div>
        )}

        <div>
          <h2 className="mb-1.5 px-2.5 text-[11px] font-medium tracking-wide text-ink-muted uppercase">
            Past researches
          </h2>

          {unpinned.length === 0 && pinned.length === 0 ? (
            <p className="px-2.5 py-2 text-xs leading-relaxed text-ink-muted">
              {query.trim()
                ? 'No sessions match this filter.'
                : 'No past sessions yet. Created sessions are bookmarked here.'}
            </p>
          ) : unpinned.length === 0 ? (
            <p className="px-2.5 py-2 text-xs text-ink-muted">All matching sessions are pinned.</p>
          ) : (
            <ul className="space-y-0.5">
              {unpinned.map((item) => (
                <SessionRow
                  key={item.id}
                  item={item}
                  isActive={activeSessionId === item.id}
                  onNavigate={onNavigate}
                  onTogglePin={(id) => setSessions(togglePinRecentSession(id))}
                  onRemove={(id) => setSessions(removeRecentSession(id))}
                />
              ))}
            </ul>
          )}
        </div>
      </nav>

      {/* Quiet API connection indicator in sidebar footer (replaces top horizontal bar) */}
      <div className="shrink-0 border-t border-white/[0.08] px-3 py-2.5">
        <SidebarApiStatus />
      </div>
    </div>
  );

  return (
    <>
      <aside
        aria-label="Research sidebar"
        style={{ width: open ? 268 : 52 }}
        className="veritas-glass-sidebar sticky top-0 z-30 hidden h-screen shrink-0 overflow-hidden transition-[width] duration-250 ease-[var(--ease-drawer)] lg:block"
      >
        {open ? (
          renderExpandedContent()
        ) : (
          <div className="flex h-full w-[52px] flex-col items-center justify-between py-3">
            <div className="flex flex-col items-center gap-2">
              <button
                type="button"
                onClick={onToggle}
                aria-label="Open sidebar"
                title="Open sidebar"
                className="inline-flex h-9 w-9 cursor-pointer items-center justify-center rounded-[5px] text-ink-secondary transition-colors duration-150 hover:bg-white/[0.08] hover:text-ink"
              >
                <PanelLeft className="h-[18px] w-[18px]" aria-hidden="true" />
              </button>

              <NavLink
                to="/"
                end
                aria-label="New research"
                title="New research"
                className={({ isActive }) =>
                  cn(
                    'mt-1 inline-flex h-9 w-9 items-center justify-center rounded-[5px] border transition-colors duration-150',
                    isActive
                      ? 'border-white/15 bg-white/[0.1] text-ink'
                      : 'border-transparent text-ink-secondary hover:bg-white/[0.08] hover:text-ink',
                  )
                }
              >
                <SquarePen className="h-[18px] w-[18px]" aria-hidden="true" />
              </NavLink>

              <button
                type="button"
                onClick={openAndSearch}
                aria-label="Search past researches"
                title="Search past researches"
                className="inline-flex h-9 w-9 cursor-pointer items-center justify-center rounded-[5px] text-ink-secondary transition-colors duration-150 hover:bg-white/[0.08] hover:text-ink"
              >
                <Search className="h-[18px] w-[18px]" aria-hidden="true" />
              </button>

              <button
                type="button"
                onClick={onToggle}
                aria-label="Pinned researches"
                title="Pinned researches"
                className="inline-flex h-9 w-9 cursor-pointer items-center justify-center rounded-[5px] text-ink-secondary transition-colors duration-150 hover:bg-white/[0.08] hover:text-ink"
              >
                <Pin className="h-[18px] w-[18px]" aria-hidden="true" />
              </button>

              <button
                type="button"
                onClick={onToggle}
                aria-label="Past researches"
                title="Past researches"
                className="inline-flex h-9 w-9 cursor-pointer items-center justify-center rounded-[5px] text-ink-secondary transition-colors duration-150 hover:bg-white/[0.08] hover:text-ink"
              >
                <FileText className="h-[18px] w-[18px]" aria-hidden="true" />
              </button>

              <NavLink
                to="/design-system"
                aria-label="UI components"
                title="UI components"
                className={({ isActive }) =>
                  cn(
                    'inline-flex h-9 w-9 items-center justify-center rounded-[5px] transition-colors duration-150',
                    isActive
                      ? 'bg-white/[0.1] text-ink'
                      : 'text-ink-secondary hover:bg-white/[0.08] hover:text-ink',
                  )
                }
              >
                <Library className="h-[18px] w-[18px]" aria-hidden="true" />
              </NavLink>
            </div>

            <div className="w-full px-1">
              <SidebarApiStatus compact />
            </div>
          </div>
        )}
      </aside>

      <AnimatePresence>
        {mobileOpen && (
          <div className="fixed inset-0 z-50 lg:hidden">
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.18, ease: EASE_OUT }}
              onClick={onCloseMobile}
              aria-hidden="true"
              className="fixed inset-0 bg-black/70 backdrop-blur-[2px]"
            />
            <motion.aside
              aria-label="Mobile research sidebar"
              initial={{ x: '-100%' }}
              animate={{ x: 0 }}
              exit={{ x: '-100%' }}
              transition={{ duration: 0.24, ease: EASE_DRAWER }}
              className="veritas-glass-sidebar fixed top-0 bottom-0 left-0 z-10"
            >
              {renderExpandedContent(onCloseMobile, true)}
            </motion.aside>
          </div>
        )}
      </AnimatePresence>
    </>
  );
}
