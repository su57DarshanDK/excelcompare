import type { ButtonHTMLAttributes, ReactNode } from 'react';
import { cn } from '../../utils/cn';

type ButtonVariant = 'primary' | 'secondary' | 'ghost' | 'outline';
type ButtonSize = 'sm' | 'md' | 'lg';

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  icon?: ReactNode;
}

const variantClasses: Record<ButtonVariant, string> = {
  primary:
    'bg-gradient-to-b from-red-500 via-red-600 to-rose-600 text-white border border-red-400/30 shadow-[0_2px_6px_rgba(220,38,38,0.28),0_10px_22px_-6px_rgba(225,29,72,0.42),inset_0_1px_0_rgba(255,255,255,0.28)] hover:from-red-500 hover:via-rose-500 hover:to-red-600 hover:shadow-[0_4px_12px_rgba(220,38,38,0.34),0_16px_30px_-6px_rgba(225,29,72,0.52),inset_0_1px_0_rgba(255,255,255,0.36)] hover:-translate-y-0.5 active:translate-y-[1px] active:scale-[0.985]',
  secondary:
    'bg-zinc-900 text-white border border-zinc-700/60 shadow-[0_2px_6px_rgba(0,0,0,0.2),inset_0_1px_0_rgba(255,255,255,0.12)] hover:bg-zinc-800 hover:-translate-y-0.5 active:translate-y-[1px] active:scale-[0.985] dark:bg-zinc-100 dark:text-zinc-950 dark:border-white/60 dark:hover:bg-white',
  outline:
    'border border-zinc-200/90 bg-white/90 text-zinc-800 shadow-[0_1px_2px_rgba(9,9,11,0.04),inset_0_1px_0_rgba(255,255,255,0.9)] backdrop-blur-sm hover:border-zinc-300 hover:bg-white hover:-translate-y-0.5 active:translate-y-[1px] active:scale-[0.985] dark:border-zinc-800 dark:bg-zinc-900/85 dark:text-zinc-200 dark:shadow-[0_2px_6px_rgba(0,0,0,0.35),inset_0_1px_0_rgba(255,255,255,0.06)] dark:hover:border-zinc-700 dark:hover:bg-zinc-900',
  ghost:
    'text-zinc-600 hover:bg-zinc-100/90 hover:text-zinc-950 active:scale-[0.985] dark:text-zinc-400 dark:hover:bg-zinc-800/70 dark:hover:text-zinc-100',
};

const sizeClasses: Record<ButtonSize, string> = {
  sm: 'h-8 px-3 text-xs gap-1.5 rounded-lg',
  md: 'h-9 px-4 text-sm gap-2 rounded-xl',
  lg: 'h-11 px-6 text-sm gap-2.5 rounded-xl font-semibold',
};

export function Button({
  variant = 'primary',
  size = 'md',
  icon,
  className,
  children,
  ...props
}: ButtonProps) {
  return (
    <button
      className={cn(
        'inline-flex items-center justify-center font-medium transition-all duration-200 ease-out focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-red-500 disabled:pointer-events-none disabled:opacity-45 cursor-pointer',
        variantClasses[variant],
        sizeClasses[size],
        className
      )}
      {...props}
    >
      {icon}
      {children}
    </button>
  );
}
