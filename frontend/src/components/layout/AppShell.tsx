import { CheckCircle2, CircleAlert, Loader2, Menu, X } from 'lucide-react';
import { useState } from 'react';
import { Link, NavLink, Outlet } from 'react-router-dom';
import { isMockApiEnabled } from '@/api/config';
import { useHealthQuery } from '@/api/useHealthQuery';
import { ConnectionBanner } from '@/components/feedback/ConnectionBanner';
import { cn } from '@/lib/cn';

const navItems = [
  { to: '/', label: 'Research home', end: true },
  { to: '/design-system', label: 'UI components', end: false },
];

function BackendStatusIndicator() {
  const mockMode = isMockApiEnabled();
  const healthQuery = useHealthQuery();

  if (mockMode) {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-[3px] border border-disputed-border bg-disputed-bg px-2 py-0.5 text-xs font-medium text-disputed">
        Mock API
      </span>
    );
  }

  if (healthQuery.isPending) {
    return (
      <span className="inline-flex items-center gap-1.5 text-xs text-ink-muted">
        <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
        <span>Connecting</span>
      </span>
    );
  }

  if (healthQuery.isError) {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-[3px] border border-contradicted-border bg-contradicted-bg px-2 py-0.5 text-xs font-medium text-contradicted">
        <CircleAlert className="h-3.5 w-3.5" aria-hidden="true" />
        <span>API offline</span>
      </span>
    );
  }

  return (
    <span className="inline-flex items-center gap-1.5 rounded-[3px] border border-supported-border bg-supported-bg px-2 py-0.5 text-xs font-medium text-supported">
      <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
      <span>API ready</span>
    </span>
  );
}

export function AppShell() {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  return (
    <div className="flex min-h-screen flex-col bg-paper text-ink">
      <a href="#main-content" className="skip-link">
        Skip to main content
      </a>

      <header className="sticky top-0 z-40 border-b border-border-subtle bg-surface/95 backdrop-blur-sm">
        <div className="mx-auto flex h-14 max-w-6xl items-center justify-between gap-4 px-4 sm:px-6">
          <div className="flex items-center gap-6">
            <Link
              to="/"
              className="flex items-center gap-2 font-serif text-lg font-semibold tracking-[-0.015em] text-ink no-underline"
            >
              <svg
                width="20"
                height="20"
                viewBox="0 0 20 20"
                fill="none"
                aria-hidden="true"
                className="shrink-0 text-accent"
              >
                <rect
                  x="2"
                  y="2.5"
                  width="16"
                  height="15"
                  rx="2"
                  stroke="currentColor"
                  strokeWidth="1.5"
                />
                <path
                  d="M5.5 7h9M5.5 10.5h6M5.5 14h4"
                  stroke="currentColor"
                  strokeWidth="1.5"
                  strokeLinecap="round"
                />
                <circle cx="14.5" cy="13.5" r="2" fill="currentColor" />
              </svg>
              <span>Veritas Research</span>
            </Link>

            <nav aria-label="Primary navigation" className="hidden items-center gap-1 sm:flex">
              {navItems.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.end}
                  className={({ isActive }) =>
                    cn(
                      'rounded-[4px] px-2.5 py-1.5 text-sm no-underline transition-colors duration-150',
                      isActive
                        ? 'bg-surface-muted font-medium text-ink'
                        : 'text-ink-secondary hover:bg-surface-muted/70 hover:text-ink',
                    )
                  }
                >
                  {item.label}
                </NavLink>
              ))}
            </nav>
          </div>

          <div className="flex items-center gap-3">
            <BackendStatusIndicator />

            <button
              type="button"
              onClick={() => setMobileMenuOpen((prev) => !prev)}
              aria-expanded={mobileMenuOpen}
              aria-controls="mobile-nav"
              aria-label={mobileMenuOpen ? 'Close navigation menu' : 'Open navigation menu'}
              className="inline-flex h-9 w-9 cursor-pointer items-center justify-center rounded-[4px] border border-border-subtle text-ink hover:bg-surface-muted sm:hidden"
            >
              {mobileMenuOpen ? (
                <X className="h-4 w-4" aria-hidden="true" />
              ) : (
                <Menu className="h-4 w-4" aria-hidden="true" />
              )}
            </button>
          </div>
        </div>

        {mobileMenuOpen && (
          <nav
            id="mobile-nav"
            aria-label="Mobile navigation"
            className="border-t border-border-subtle bg-surface px-4 py-2 sm:hidden"
          >
            <div className="flex flex-col gap-1">
              {navItems.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.end}
                  onClick={() => setMobileMenuOpen(false)}
                  className={({ isActive }) =>
                    cn(
                      'flex min-h-11 items-center rounded-[4px] px-3 text-sm no-underline',
                      isActive
                        ? 'bg-surface-muted font-medium text-ink'
                        : 'text-ink-secondary hover:bg-surface-muted/70 hover:text-ink',
                    )
                  }
                >
                  {item.label}
                </NavLink>
              ))}
            </div>
          </nav>
        )}
      </header>

      <ConnectionBanner />

      <main id="main-content" tabIndex={-1} className="flex-1 outline-none">
        <Outlet />
      </main>

      <footer className="border-t border-border-subtle bg-surface/60">
        <div className="mx-auto flex max-w-6xl flex-col gap-2 px-4 py-5 text-xs leading-relaxed text-ink-muted sm:flex-row sm:items-center sm:justify-between sm:px-6">
          <p>
            Veritas Research evaluates whether collected source passages support a claim. It does
            not guarantee universal truth or complete literature coverage.
          </p>
          <p className="shrink-0 font-mono text-[11px]">Cosmo Hacks 2026</p>
        </div>
      </footer>
    </div>
  );
}
