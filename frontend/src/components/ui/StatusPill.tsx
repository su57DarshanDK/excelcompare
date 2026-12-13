import { CheckCircle2, Loader2, WifiOff } from 'lucide-react';
import { cn } from '../../utils/cn';

interface StatusPillProps {
  status: 'loading' | 'connected' | 'error';
  latencyMs: number | null;
  onClick?: () => void;
}

export function StatusPill({ status, latencyMs, onClick }: StatusPillProps) {
  const label =
    status === 'connected'
      ? `API Connected${latencyMs ? ` · ${latencyMs}ms` : ''}`
      : status === 'loading'
        ? 'Checking API...'
        : 'API Unreachable';

  const containerClass =
    status === 'connected'
      ? 'border-[#D9DDE0] bg-[#FFFFFF]/95 text-[#303638] dark:border-[#89939A]/35 dark:bg-[#303638]/85 dark:text-[#F0EEE8]'
      : status === 'loading'
        ? 'border-[#C6AD83]/70 border-dashed bg-[#FAF8F3] text-[#5B4B30] dark:border-[#C6AD83]/40 dark:bg-[#303638]/80 dark:text-[#E2D2B5]'
        : 'border-[#303638] border-2 bg-[#F0EEE8] text-[#171B1D] dark:border-[#D9DDE0] dark:bg-[#171B1D]/90 dark:text-[#F0EEE8]';

  return (
    <button
      type="button"
      onClick={onClick}
      title="Click to re-check backend /api/health"
      className={cn(
        'inline-flex items-center gap-2 rounded-full border px-3 py-1 text-xs font-medium backdrop-blur-sm transition-colors cursor-pointer hover:opacity-90',
        containerClass
      )}
    >
      {status === 'connected' ? (
        <CheckCircle2 className="h-3.5 w-3.5 text-[#60796A] dark:text-[#A8BBAE]" />
      ) : status === 'loading' ? (
        <Loader2 className="h-3.5 w-3.5 animate-spin text-[#8C744E] dark:text-[#C6AD83]" />
      ) : (
        <WifiOff className="h-3.5 w-3.5 text-[#171B1D] dark:text-[#F0EEE8]" />
      )}
      <span>{label}</span>
    </button>
  );
}
