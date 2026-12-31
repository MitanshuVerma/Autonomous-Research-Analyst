import { cn } from '@/lib/cn';

export function Skeleton({ className }: { className?: string }) {
  return (
    <div
      aria-hidden="true"
      className={cn('veritas-skeleton rounded-[4px] bg-surface-muted', className)}
    />
  );
}

export function SkeletonText({ lines = 3, className }: { lines?: number; className?: string }) {
  return (
    <div aria-hidden="true" className={cn('space-y-2.5', className)}>
      {Array.from({ length: lines }).map((_, idx) => (
        <Skeleton key={idx} className={cn('h-3.5', idx === lines - 1 ? 'w-3/5' : 'w-full')} />
      ))}
    </div>
  );
}
