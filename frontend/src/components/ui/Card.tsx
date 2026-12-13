import type { HTMLAttributes, ReactNode } from 'react';
import { cn } from '../../utils/cn';

interface CardProps extends HTMLAttributes<HTMLDivElement> {
  children: ReactNode;
  interactive?: boolean;
}

export function Card({
  className,
  children,
  interactive = false,
  ...props
}: CardProps) {
  return (
    <div
      className={cn(
        'rounded-2xl border border-[#D9DDE0] bg-[#FFFFFF]/96 backdrop-blur-md surface-elevated transition-all duration-200 dark:border-[#D9DDE0]/24 dark:bg-[#2E3539]/94 print-card',
        interactive &&
          'surface-elevated-hover hover:-translate-y-0.5 hover:border-[#89939A] dark:hover:border-[#A8BBAE]/60',
        className
      )}
      {...props}
    >
      {children}
    </div>
  );
}

export function CardHeader({
  className,
  children,
  ...props
}: CardProps) {
  return (
    <div
      className={cn(
        'flex items-start justify-between gap-4 border-b border-[#D9DDE0]/85 px-6 py-4 dark:border-[#D9DDE0]/18',
        className
      )}
      {...props}
    >
      {children}
    </div>
  );
}

export function CardTitle({
  className,
  children,
}: {
  className?: string;
  children: ReactNode;
}) {
  return (
    <h3
      className={cn(
        'text-sm font-semibold tracking-tight text-[#171B1D] dark:text-[#F0EEE8]',
        className
      )}
    >
      {children}
    </h3>
  );
}

export function CardDescription({
  className,
  children,
}: {
  className?: string;
  children: ReactNode;
}) {
  return (
    <p className={cn('text-xs text-[#5E676E] dark:text-[#B4BDC3]', className)}>
      {children}
    </p>
  );
}

export function CardContent({ className, children, ...props }: CardProps) {
  return (
    <div className={cn('px-6 py-5', className)} {...props}>
      {children}
    </div>
  );
}
