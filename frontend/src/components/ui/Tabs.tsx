import { useId, useRef, type KeyboardEvent, type ReactNode } from 'react';
import { cn } from '@/lib/cn';

export interface TabItem {
  id: string;
  label: string;
  count?: number;
  disabled?: boolean;
}

export function Tabs({
  items,
  activeId,
  onChange,
  ariaLabel,
  className,
}: {
  items: TabItem[];
  activeId: string;
  onChange: (id: string) => void;
  ariaLabel: string;
  className?: string;
}) {
  const baseId = useId();
  const buttonRefs = useRef<Array<HTMLButtonElement | null>>([]);

  const handleKeyDown = (event: KeyboardEvent<HTMLButtonElement>, index: number) => {
    const enabledIndexes = items
      .map((item, idx) => (item.disabled ? -1 : idx))
      .filter((idx) => idx >= 0);

    if (enabledIndexes.length === 0) return;

    const currentPos = enabledIndexes.indexOf(index);
    let targetIndex: number | undefined;

    if (event.key === 'ArrowRight') {
      targetIndex = enabledIndexes[(currentPos + 1) % enabledIndexes.length];
    } else if (event.key === 'ArrowLeft') {
      targetIndex =
        enabledIndexes[(currentPos - 1 + enabledIndexes.length) % enabledIndexes.length];
    } else if (event.key === 'Home') {
      targetIndex = enabledIndexes[0];
    } else if (event.key === 'End') {
      targetIndex = enabledIndexes[enabledIndexes.length - 1];
    }

    if (targetIndex !== undefined) {
      event.preventDefault();
      const targetItem = items[targetIndex];
      if (targetItem) {
        onChange(targetItem.id);
        buttonRefs.current[targetIndex]?.focus();
      }
    }
  };

  return (
    <div
      role="tablist"
      aria-label={ariaLabel}
      className={cn(
        'flex items-center gap-1 overflow-x-auto border-b border-border-subtle',
        className,
      )}
    >
      {items.map((item, index) => {
        const isActive = item.id === activeId;
        return (
          <button
            key={item.id}
            ref={(el) => {
              buttonRefs.current[index] = el;
            }}
            id={`${baseId}-tab-${item.id}`}
            role="tab"
            type="button"
            disabled={item.disabled}
            aria-selected={isActive}
            tabIndex={isActive ? 0 : -1}
            onClick={() => onChange(item.id)}
            onKeyDown={(event) => handleKeyDown(event, index)}
            className={cn(
              'relative -mb-px inline-flex min-h-10 cursor-pointer items-center gap-2 border-b-2 px-3 py-2 text-sm whitespace-nowrap transition-colors duration-150',
              isActive
                ? 'border-accent font-medium text-ink'
                : 'border-transparent text-ink-secondary hover:border-border-strong hover:text-ink',
              'disabled:cursor-not-allowed disabled:opacity-50',
            )}
          >
            <span>{item.label}</span>
            {typeof item.count === 'number' && (
              <span
                className={cn(
                  'rounded-full px-1.5 py-0.5 text-[11px] font-medium tabular-nums',
                  isActive ? 'bg-accent-soft text-accent' : 'bg-surface-muted text-ink-muted',
                )}
              >
                {item.count}
              </span>
            )}
          </button>
        );
      })}
    </div>
  );
}

export function TabPanel({
  active,
  children,
  className,
}: {
  active: boolean;
  children: ReactNode;
  className?: string;
}) {
  if (!active) return null;
  return (
    <div role="tabpanel" className={cn('pt-5', className)}>
      {children}
    </div>
  );
}
