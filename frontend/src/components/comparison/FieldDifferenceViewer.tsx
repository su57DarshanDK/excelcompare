import { ArrowRight, FileDiff } from 'lucide-react';
import type { FieldDifference } from '../../types/api';
import { Badge } from '../ui/Badge';

interface FieldDifferenceViewerProps {
  differences: FieldDifference[];
}

export function FieldDifferenceViewer({
  differences,
}: FieldDifferenceViewerProps) {
  if (differences.length === 0) {
    return (
      <div className="rounded-xl border border-zinc-200/80 bg-zinc-50/70 px-4 py-3 text-xs text-zinc-500 dark:border-zinc-800 dark:bg-zinc-950/60 dark:text-zinc-400">
        No field-level differences detected across selected comparison fields.
      </div>
    );
  }

  return (
    <div className="overflow-hidden rounded-xl border border-zinc-200/90 dark:border-zinc-800">
      <div className="flex items-center justify-between border-b border-zinc-200/80 bg-zinc-50 px-4 py-2.5 dark:border-zinc-800 dark:bg-zinc-900/70">
        <div className="flex items-center gap-2 text-xs font-semibold text-zinc-900 dark:text-zinc-100">
          <FileDiff className="h-3.5 w-3.5 text-amber-500" />
          <span>Field-Level Differences ({differences.length})</span>
        </div>
      </div>
      <div className="divide-y divide-zinc-100 dark:divide-zinc-800/80">
        {differences.map((diff) => (
          <div
            key={`${diff.field_name}->${diff.target_field_name}`}
            className="grid grid-cols-1 gap-2 px-4 py-3 text-xs sm:grid-cols-12 sm:items-center dark:bg-[#0b0d12]"
          >
            <div className="sm:col-span-4">
              <p className="font-semibold text-zinc-900 dark:text-zinc-100">
                {diff.field_name}
              </p>
              {diff.target_field_name !== diff.field_name && (
                <p className="font-mono text-[10px] text-zinc-400">
                  mapped &rarr; {diff.target_field_name}
                </p>
              )}
            </div>

            <div className="flex flex-wrap items-center gap-2 font-mono sm:col-span-6">
              <span className="rounded-md border border-red-200/80 bg-red-50/70 px-2 py-1 text-red-700 dark:border-red-500/25 dark:bg-red-500/10 dark:text-rose-300">
                {diff.previous_value === '' ? '<empty>' : diff.previous_value}
              </span>
              <ArrowRight className="h-3.5 w-3.5 shrink-0 text-zinc-400" />
              <span className="rounded-md border border-emerald-200/80 bg-emerald-50/70 px-2 py-1 text-emerald-700 dark:border-emerald-500/25 dark:bg-emerald-500/10 dark:text-emerald-300">
                {diff.current_value === '' ? '<empty>' : diff.current_value}
              </span>
            </div>

            <div className="flex flex-wrap justify-start gap-1 sm:col-span-2 sm:justify-end">
              {diff.applied_rules.slice(0, 2).map((rule) => (
                <Badge key={rule} tone="neutral" className="text-[10px]">
                  {rule}
                </Badge>
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
