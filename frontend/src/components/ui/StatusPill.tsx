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

  const dotClass =
    status === 'connected'
      ? 'bg-emerald-500'
      : status === 'loading'
        ? 'bg-amber-400 animate-pulse'
        : 'bg-red-500';

  const containerClass =
    status === 'connected'
      ? 'border-zinc-200 bg-white/80 text-zinc-700 dark:border-zinc-800 dark:bg-zinc-900/80 dark:text-zinc-200'
      : status === 'loading'
        ? 'border-amber-200 bg-amber-50/70 text-amber-800 dark:border-amber-500/20 dark:bg-amber-500/10 dark:text-amber-300'
        : 'border-red-200 bg-red-50/70 text-red-800 dark:border-red-500/25 dark:bg-red-500/10 dark:text-red-300';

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
      <span className={cn('h-2 w-2 rounded-full', dotClass)} />
      <span>{label}</span>
    </button>
  );
}
