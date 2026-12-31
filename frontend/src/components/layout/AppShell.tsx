import { PanelLeft } from 'lucide-react';
import { useState } from 'react';
import { Link, Outlet, useLocation } from 'react-router-dom';
import { Galaxy } from '@/components/reactbits';
import { cn } from '@/lib/cn';
import { Sidebar } from './Sidebar';

const SIDEBAR_STORAGE_KEY = 'veritas.sidebar.open';

function readInitialSidebarOpen(): boolean {
  try {
    const stored = window.localStorage.getItem(SIDEBAR_STORAGE_KEY);
    if (stored === 'false') return false;
    return true;
  } catch {
    return true;
  }
}

export interface AppShellOutletContext {
  sidebarOpen: boolean;
  setHeroSettled: (settled: boolean) => void;
}

export function AppShell() {
  const location = useLocation();
  const isHomeRoute = location.pathname === '/';

  const [sidebarOpen, setSidebarOpen] = useState<boolean>(() => readInitialSidebarOpen());
  const [mobileSidebarOpen, setMobileSidebarOpen] = useState(false);
  const [heroSettled, setHeroSettled] = useState(false);

  const hideStaticBrand = isHomeRoute && !heroSettled;

  const toggleSidebar = () => {
    setSidebarOpen((prev) => {
      const next = !prev;
      try {
        window.localStorage.setItem(SIDEBAR_STORAGE_KEY, String(next));
      } catch {
        // Ignore storage errors.
      }
      return next;
    });
  };

  return (
    <div className="relative isolate flex min-h-screen w-full overflow-x-clip bg-paper text-ink">
      {/* Continuous WebGL Galaxy starfield behind the translucent glass sidebar & full page */}
      <div aria-hidden="true" className="pointer-events-none fixed inset-0 z-0 overflow-hidden">
        <Galaxy
          focal={[0.62, 0.45]}
          density={1.1}
          starSpeed={0.35}
          speed={0.55}
          glowIntensity={0.32}
          saturation={0.28}
          twinkleIntensity={0.42}
          flareIntensity={0.3}
          rotationSpeed={0.04}
          mouseInteraction
          mouseRepulsion
          repulsionStrength={1.6}
          clickWarp
          starColors={['#F8FAFC', '#CBD5E1', '#93C5FD', '#38BDF8']}
          backgroundColor="#050608"
          transparent={false}
          opacity={0.92}
        />
      </div>

      <a href="#main-content" className="skip-link">
        Skip to main content
      </a>

      <Sidebar
        open={sidebarOpen}
        onToggle={toggleSidebar}
        mobileOpen={mobileSidebarOpen}
        onCloseMobile={() => setMobileSidebarOpen(false)}
        hideBrand={hideStaticBrand}
      />

      <div className="relative z-10 flex w-full min-w-0 flex-1 flex-col">
        {/* Floating minimal top-left controls (no full-width horizontal header bar) */}
        <div className="pointer-events-none fixed top-3.5 left-4 z-30 flex items-center gap-3 lg:left-[72px]">
          <button
            type="button"
            onClick={() => setMobileSidebarOpen(true)}
            aria-expanded={mobileSidebarOpen}
            aria-label="Open navigation menu"
            className="pointer-events-auto inline-flex h-9 w-9 shrink-0 cursor-pointer items-center justify-center rounded-[4px] border border-white/15 bg-paper/40 text-ink backdrop-blur-md transition-colors duration-150 hover:bg-white/[0.1] lg:hidden"
          >
            <PanelLeft className="h-4 w-4" aria-hidden="true" />
          </button>

          {!sidebarOpen && (
            <Link
              to="/"
              className={cn(
                'pointer-events-auto hidden font-serif text-base font-medium tracking-[-0.01em] text-ink no-underline transition-opacity duration-150 lg:inline',
                hideStaticBrand ? 'pointer-events-none opacity-0' : 'opacity-100',
              )}
            >
              Veritas Research
            </Link>
          )}

          <Link
            to="/"
            className={cn(
              'pointer-events-auto font-serif text-base font-medium tracking-[-0.01em] text-ink no-underline transition-opacity duration-150 lg:hidden',
              hideStaticBrand ? 'pointer-events-none opacity-0' : 'opacity-100',
            )}
          >
            Veritas Research
          </Link>
        </div>

        <main id="main-content" tabIndex={-1} className="min-w-0 flex-1 outline-none">
          <Outlet context={{ sidebarOpen, setHeroSettled } satisfies AppShellOutletContext} />
        </main>

        <footer className="relative z-10 px-4 py-4 text-center sm:px-6">
          <p className="text-xs leading-relaxed text-ink-muted">
            Veritas Research evaluates whether collected source passages support a claim. It does
            not guarantee universal truth or complete literature coverage.
          </p>
        </footer>
      </div>
    </div>
  );
}
