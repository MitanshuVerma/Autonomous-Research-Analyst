import { Loader2 } from 'lucide-react';
import type { ButtonHTMLAttributes, ReactNode } from 'react';
import { cn } from '@/lib/cn';

export type ButtonVariant = 'primary' | 'secondary' | 'ghost' | 'danger';
export type ButtonSize = 'sm' | 'md' | 'lg';

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  isLoading?: boolean;
  leftIcon?: ReactNode;
  rightIcon?: ReactNode;
}

const variantClasses: Record<ButtonVariant, string> = {
  primary: 'border border-white/25 bg-accent text-accent-ink font-semibold hover:bg-white',
  secondary:
    'border border-border-strong bg-surface-elevated text-ink hover:bg-[#1a1f29] hover:border-white/25',
  ghost:
    'border border-transparent bg-transparent text-ink-secondary hover:bg-surface-muted hover:text-ink',
  danger:
    'border border-contradicted-border bg-contradicted-bg text-contradicted hover:bg-[rgba(239,68,68,0.18)]',
};

const sizeClasses: Record<ButtonSize, string> = {
  sm: 'min-h-8 gap-1.5 px-2.5 py-1 text-[0.8125rem]',
  md: 'min-h-9 gap-2 px-3.5 py-1.5 text-sm',
  lg: 'min-h-11 gap-2 px-5 py-2.5 text-[0.9375rem]',
};

export function Button({
  variant = 'secondary',
  size = 'md',
  isLoading = false,
  leftIcon,
  rightIcon,
  disabled,
  className,
  children,
  type = 'button',
  ...props
}: ButtonProps) {
  const isDisabled = disabled || isLoading;

  return (
    <button
      type={type}
      disabled={isDisabled}
      aria-busy={isLoading || undefined}
      className={cn(
        'group inline-flex cursor-pointer items-center justify-center rounded-[4px] font-medium whitespace-nowrap select-none',
        'transition-[background-color,border-color,color,transform] duration-150 ease-[var(--ease-out)]',
        'active:scale-[0.97] disabled:pointer-events-none disabled:opacity-45',
        variantClasses[variant],
        sizeClasses[size],
        className,
      )}
      {...props}
    >
      {isLoading ? (
        <Loader2 className="h-3.5 w-3.5 shrink-0 animate-spin" aria-hidden="true" />
      ) : (
        leftIcon && <span className="inline-flex shrink-0 items-center">{leftIcon}</span>
      )}
      <span>{children}</span>
      {!isLoading && rightIcon && (
        <span className="inline-flex shrink-0 items-center transition-transform duration-150 ease-[var(--ease-out)] group-hover:translate-x-0.5">
          {rightIcon}
        </span>
      )}
    </button>
  );
}
