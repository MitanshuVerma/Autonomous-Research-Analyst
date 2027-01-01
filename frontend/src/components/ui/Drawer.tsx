import { X } from 'lucide-react';
import { AnimatePresence, motion } from 'motion/react';
import { useEffect, useId, useRef, type ReactNode } from 'react';
import { cn } from '@/lib/cn';
import { EASE_DRAWER, EASE_OUT } from '@/lib/motion';

export interface DrawerProps {
  open: boolean;
  onClose: () => void;
  title: string;
  subtitle?: ReactNode;
  children: ReactNode;
  footer?: ReactNode;
  className?: string;
}

/**
 * Accessible right-hand slide-over drawer used for passage inspection
 * and the Phase 9 evidence inspector so the reader never loses their place.
 */
export function Drawer({
  open,
  onClose,
  title,
  subtitle,
  children,
  footer,
  className,
}: DrawerProps) {
  const titleId = useId();
  const panelRef = useRef<HTMLDivElement | null>(null);
  const previousFocusRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    if (!open) return;

    previousFocusRef.current =
      document.activeElement instanceof HTMLElement ? document.activeElement : null;

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        event.preventDefault();
        onClose();
      }
    };

    const originalOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    document.addEventListener('keydown', handleKeyDown);
    panelRef.current?.focus();

    return () => {
      document.body.style.overflow = originalOverflow;
      document.removeEventListener('keydown', handleKeyDown);
      previousFocusRef.current?.focus();
    };
  }, [open, onClose]);

  return (
    <AnimatePresence>
      {open && (
        <div className="fixed inset-0 z-50 flex justify-end">
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.2, ease: EASE_OUT }}
            onClick={onClose}
            aria-hidden="true"
            className="fixed inset-0 bg-black/65 backdrop-blur-[2px]"
          />

          <motion.div
            ref={panelRef}
            role="dialog"
            aria-modal="true"
            aria-labelledby={titleId}
            tabIndex={-1}
            initial={{ x: '100%' }}
            animate={{ x: 0 }}
            exit={{ x: '100%' }}
            transition={{ duration: 0.28, ease: EASE_DRAWER }}
            className={cn(
              'relative z-10 flex h-full w-full max-w-xl flex-col border-l border-white/[0.14] bg-[#0b0e15]/94 shadow-[-20px_0_60px_-20px_rgba(0,0,0,0.85)] backdrop-blur-2xl outline-none',
              className,
            )}
          >
            <div className="flex shrink-0 items-start justify-between gap-4 border-b border-white/[0.09] px-5 py-4 sm:px-6">
              <div className="min-w-0 space-y-1.5">
                <h2 id={titleId} className="font-serif text-lg font-medium leading-snug text-ink">
                  {title}
                </h2>
                {subtitle && <div className="text-xs text-ink-secondary">{subtitle}</div>}
              </div>

              <button
                type="button"
                onClick={onClose}
                aria-label="Close panel"
                className="inline-flex h-8 w-8 shrink-0 cursor-pointer items-center justify-center rounded-[4px] border border-transparent text-ink-muted transition-colors duration-150 hover:border-white/10 hover:bg-white/[0.07] hover:text-ink"
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </button>
            </div>

            <div className="flex-1 overflow-y-auto px-5 py-5 sm:px-6">{children}</div>

            {footer && (
              <div className="shrink-0 border-t border-white/[0.09] bg-paper/50 px-5 py-3.5 sm:px-6">
                {footer}
              </div>
            )}
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  );
}
