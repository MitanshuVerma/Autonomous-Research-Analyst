import type { HTMLAttributes, ReactNode } from 'react';
import { cn } from '@/lib/cn';

export function PageTitle({
  children,
  className,
  ...props
}: HTMLAttributes<HTMLHeadingElement> & { children: ReactNode }) {
  return (
    <h1
      className={cn(
        'font-serif text-[2rem] font-medium leading-[1.15] tracking-[-0.02em] text-ink text-balance sm:text-[2.5rem]',
        className,
      )}
      {...props}
    >
      {children}
    </h1>
  );
}

export function SectionTitle({
  children,
  className,
  ...props
}: HTMLAttributes<HTMLHeadingElement> & { children: ReactNode }) {
  return (
    <h2
      className={cn(
        'font-serif text-xl font-medium leading-[1.25] tracking-[-0.01em] text-ink text-balance sm:text-[1.375rem]',
        className,
      )}
      {...props}
    >
      {children}
    </h2>
  );
}

export function Prose({
  children,
  className,
  ...props
}: HTMLAttributes<HTMLParagraphElement> & { children: ReactNode }) {
  return (
    <p
      className={cn('max-w-[68ch] text-[0.9375rem] leading-[1.65] text-ink-secondary', className)}
      {...props}
    >
      {children}
    </p>
  );
}

export function InlineCode({
  children,
  className,
  ...props
}: HTMLAttributes<HTMLElement> & { children: ReactNode }) {
  return (
    <code
      className={cn(
        'rounded-[3px] border border-border-subtle bg-surface-muted px-1.5 py-0.5 font-mono text-[0.8125em] text-ink',
        className,
      )}
      {...props}
    >
      {children}
    </code>
  );
}
