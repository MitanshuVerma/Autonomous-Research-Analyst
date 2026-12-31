import type { ReactNode } from 'react';
import { cn } from '@/lib/cn';

export function PageContainer({
  children,
  className,
  size = 'default',
}: {
  children: ReactNode;
  className?: string;
  size?: 'narrow' | 'default' | 'wide';
}) {
  const maxWidth = size === 'narrow' ? 'max-w-3xl' : size === 'wide' ? 'max-w-7xl' : 'max-w-6xl';

  return <div className={cn('mx-auto w-full px-4 sm:px-6', maxWidth, className)}>{children}</div>;
}
