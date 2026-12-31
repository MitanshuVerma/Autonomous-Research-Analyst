import type {
  InputHTMLAttributes,
  LabelHTMLAttributes,
  ReactNode,
  TextareaHTMLAttributes,
} from 'react';
import { cn } from '@/lib/cn';

export function FieldLabel({
  children,
  className,
  ...props
}: LabelHTMLAttributes<HTMLLabelElement> & { children: ReactNode }) {
  return (
    <label className={cn('block text-[0.8125rem] font-medium text-ink', className)} {...props}>
      {children}
    </label>
  );
}

export function FieldHint({
  id,
  children,
  className,
}: {
  id?: string;
  children: ReactNode;
  className?: string;
}) {
  return (
    <p id={id} className={cn('text-xs leading-relaxed text-ink-muted', className)}>
      {children}
    </p>
  );
}

export function FieldError({
  id,
  children,
  className,
}: {
  id?: string;
  children: ReactNode;
  className?: string;
}) {
  return (
    <p id={id} role="alert" className={cn('text-xs font-medium text-contradicted', className)}>
      {children}
    </p>
  );
}

const controlBase =
  'w-full rounded-[6px] border bg-surface-muted px-3.5 py-2.5 text-sm text-ink placeholder:text-ink-muted transition-[border-color,background-color,box-shadow] duration-150 ease-[var(--ease-out)] focus-visible:border-accent focus-visible:bg-[#191e28] focus-visible:outline-2 focus-visible:outline-accent/50 focus-visible:outline-offset-0 disabled:cursor-not-allowed disabled:opacity-55';

export interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  hasError?: boolean;
}

export function Input({ hasError = false, className, ...props }: InputProps) {
  return (
    <input
      aria-invalid={hasError || undefined}
      className={cn(
        controlBase,
        'min-h-10',
        hasError ? 'border-contradicted' : 'border-border-strong hover:border-[#465063]',
        className,
      )}
      {...props}
    />
  );
}

export interface TextareaProps extends TextareaHTMLAttributes<HTMLTextAreaElement> {
  hasError?: boolean;
}

export function Textarea({ hasError = false, className, ...props }: TextareaProps) {
  return (
    <textarea
      aria-invalid={hasError || undefined}
      className={cn(
        controlBase,
        'min-h-28 resize-y leading-relaxed',
        hasError ? 'border-contradicted' : 'border-border-strong hover:border-[#465063]',
        className,
      )}
      {...props}
    />
  );
}
