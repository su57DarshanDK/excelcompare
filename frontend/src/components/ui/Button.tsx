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
    'bg-gradient-to-b from-[#6A8675] via-[#5C7667] to-[#4E6457] text-[#F0EEE8] border border-[#45594D] shadow-[0_3px_8px_rgba(23,27,29,0.16),0_12px_26px_-8px_rgba(96,121,106,0.46),inset_0_1px_0_rgba(240,238,232,0.3)] hover:from-[#72907E] hover:via-[#60796A] hover:to-[#536B5D] hover:shadow-[0_6px_14px_rgba(23,27,29,0.22),0_16px_30px_-8px_rgba(96,121,106,0.55),inset_0_1px_0_rgba(240,238,232,0.36)] hover:-translate-y-0.5 active:translate-y-[1px] active:scale-[0.985] dark:bg-gradient-to-b dark:from-[#BED1C4] dark:via-[#A8BBAE] dark:to-[#91A998] dark:text-[#14181A] dark:border-[#D9DDE0]/60 dark:shadow-[0_4px_14px_rgba(9,12,14,0.45),0_14px_30px_-8px_rgba(168,187,174,0.34),inset_0_1px_0_rgba(255,255,255,0.65)] dark:hover:from-[#CAE0D1] dark:hover:via-[#B5C7BB] dark:hover:to-[#9BB3A2] dark:hover:shadow-[0_6px_18px_rgba(9,12,14,0.52),0_18px_36px_-8px_rgba(168,187,174,0.44)]',
  secondary:
    'bg-[#E4E1DA] text-[#171B1D] border border-[#C8CDD2] shadow-[0_1px_3px_rgba(23,27,29,0.07),inset_0_1px_0_rgba(255,255,255,0.8)] hover:bg-[#D9DDE0] hover:-translate-y-0.5 active:translate-y-[1px] active:scale-[0.985] dark:bg-[#353C3F] dark:text-[#F0EEE8] dark:border-[#D9DDE0]/24 dark:shadow-[0_2px_8px_rgba(9,12,14,0.38),inset_0_1px_0_rgba(240,238,232,0.10)] dark:hover:bg-[#3F474B] dark:hover:border-[#D9DDE0]/36',
  outline:
    'border border-[#D9DDE0] bg-[#FFFFFF] text-[#303638] shadow-[0_1px_3px_rgba(23,27,29,0.05),inset_0_1px_0_rgba(255,255,255,0.95)] backdrop-blur-sm hover:border-[#89939A] hover:bg-[#FAF9F5] hover:-translate-y-0.5 active:translate-y-[1px] active:scale-[0.985] dark:border-[#D9DDE0]/24 dark:bg-[#2F3538]/90 dark:text-[#E5E8EA] dark:shadow-[0_2px_8px_rgba(9,12,14,0.36),inset_0_1px_0_rgba(240,238,232,0.09)] dark:hover:border-[#A8BBAE]/60 dark:hover:bg-[#363D41] dark:hover:text-[#F0EEE8]',
  ghost:
    'text-[#5E676E] hover:bg-[#E7E4DD] hover:text-[#171B1D] active:scale-[0.985] dark:text-[#B4BDC3] dark:hover:bg-[#353C3F]/90 dark:hover:text-[#F0EEE8]',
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
        'inline-flex items-center justify-center font-medium transition-all duration-200 ease-out focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#60796A] dark:focus-visible:outline-[#A8BBAE] disabled:pointer-events-none disabled:opacity-45 cursor-pointer',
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
