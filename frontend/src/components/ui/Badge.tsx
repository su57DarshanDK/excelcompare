import type { ReactNode } from 'react';
import { cn } from '../../utils/cn';

type BadgeTone =
  | 'neutral'
  | 'sage'
  | 'champagne'
  | 'platinum'
  | 'graphite'
  | 'crimson'
  | 'emerald'
  | 'amber'
  | 'rose'
  | 'sky';

const toneClasses: Record<BadgeTone, string> = {
  neutral:
    'bg-[#F0EEE8] text-[#303638] ring-[#D9DDE0] dark:bg-[#303638]/85 dark:text-[#D9DDE0] dark:ring-[#89939A]/35',
  sage:
    'bg-[#E6ECE7] text-[#35463C] ring-[#A8BBAE] dark:bg-[#60796A]/22 dark:text-[#A8BBAE] dark:ring-[#A8BBAE]/40',
  champagne:
    'bg-[#F5EFE4] text-[#5B4B30] ring-[#C6AD83]/70 dark:bg-[#C6AD83]/14 dark:text-[#E2D2B5] dark:ring-[#C6AD83]/35',
  platinum:
    'bg-[#E6ECE7] text-[#35463C] ring-[#A8BBAE] dark:bg-[#60796A]/22 dark:text-[#A8BBAE] dark:ring-[#A8BBAE]/40',
  graphite:
    'bg-[#303638] text-[#F0EEE8] ring-[#89939A]/40 dark:bg-[#F0EEE8] dark:text-[#171B1D] dark:ring-[#D9DDE0]',
  crimson:
    'bg-[#E6ECE7] text-[#35463C] ring-[#A8BBAE] dark:bg-[#60796A]/22 dark:text-[#A8BBAE] dark:ring-[#A8BBAE]/40',
  emerald:
    'bg-[#E6ECE7] text-[#35463C] ring-[#60796A]/45 dark:bg-[#60796A]/25 dark:text-[#A8BBAE] dark:ring-[#A8BBAE]/45',
  amber:
    'bg-[#F5EFE4] text-[#5B4B30] ring-[#C6AD83]/80 dark:bg-[#C6AD83]/14 dark:text-[#E2D2B5] dark:ring-[#C6AD83]/35',
  rose:
    'bg-[#303638] text-[#F0EEE8] ring-[#89939A] dark:bg-[#F0EEE8]/15 dark:text-[#F0EEE8] dark:ring-[#D9DDE0]/45',
  sky:
    'bg-[#F0EEE8] text-[#303638] ring-[#89939A]/45 dark:bg-[#303638]/80 dark:text-[#D9DDE0] dark:ring-[#89939A]/40',
};

export function Badge({
  tone = 'neutral',
  className,
  children,
}: {
  tone?: BadgeTone;
  className?: string;
  children: ReactNode;
}) {
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset',
        toneClasses[tone],
        className
      )}
    >
      {children}
    </span>
  );
}
