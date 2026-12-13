import {
  AlertTriangle,
  CheckCircle2,
  CopyCheck,
  FileDiff,
  FilePlus2,
  FileX2,
} from 'lucide-react';
import type { ComparisonSummary } from '../../types/api';
import { Card, CardContent } from '../ui/Card';
import { TiltSurface } from '../ui/TiltSurface';

interface ComparisonSummaryCardsProps {
  summary: ComparisonSummary;
}

export function ComparisonSummaryCards({ summary }: ComparisonSummaryCardsProps) {
  const totalInvalid =
    summary.invalid_file_a_records + summary.invalid_file_b_records;

  const cards = [
    {
      label: 'Matched Records',
      value: summary.matched_records.toLocaleString(),
      caption: `Unchanged across ${summary.total_file_a_records.toLocaleString()} A / ${summary.total_file_b_records.toLocaleString()} B`,
      icon: CheckCircle2,
      iconClass:
        'border-emerald-200 bg-emerald-50 text-emerald-600 dark:border-emerald-500/20 dark:bg-emerald-500/12 dark:text-emerald-400',
    },
    {
      label: 'Changed Records',
      value: summary.changed_records.toLocaleString(),
      caption: 'Matched ID with field value diffs',
      icon: FileDiff,
      iconClass:
        'border-amber-200 bg-amber-50 text-amber-600 dark:border-amber-500/20 dark:bg-amber-500/12 dark:text-amber-400',
    },
    {
      label: 'Missing (File A Only)',
      value: summary.missing_records.toLocaleString(),
      caption: 'Unmatched baseline occurrences',
      icon: FileX2,
      iconClass:
        'border-red-200 bg-red-50 text-red-600 dark:border-red-500/20 dark:bg-red-500/12 dark:text-rose-400',
    },
    {
      label: 'New (File B Only)',
      value: summary.new_records.toLocaleString(),
      caption: 'Unmatched target occurrences',
      icon: FilePlus2,
      iconClass:
        'border-sky-200 bg-sky-50 text-sky-600 dark:border-sky-500/20 dark:bg-sky-500/12 dark:text-sky-400',
    },
    {
      label: 'Duplicate Keys',
      value: `${summary.duplicate_groups.toLocaleString()} grp`,
      caption: `${summary.duplicate_rows.toLocaleString()} result row(s) flagged orthogonally`,
      icon: CopyCheck,
      iconClass:
        'border-amber-200 bg-amber-50 text-amber-600 dark:border-amber-500/20 dark:bg-amber-500/12 dark:text-amber-400',
    },
    {
      label: 'Invalid Key Rows',
      value: totalInvalid.toLocaleString(),
      caption: `${summary.invalid_file_a_records} File A · ${summary.invalid_file_b_records} File B`,
      icon: AlertTriangle,
      iconClass:
        'border-rose-200 bg-rose-50 text-rose-600 dark:border-rose-500/20 dark:bg-rose-500/12 dark:text-rose-400',
    },
  ];

  return (
    <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
      {cards.map((card) => {
        const Icon = card.icon;
        return (
          <TiltSurface key={card.label} maxTiltDeg={5.5} liftPx={4}>
            <Card className="h-full surface-elevated-hover hover:border-red-500/35 dark:hover:border-red-500/40">
              <CardContent className="flex items-start justify-between gap-2 p-5">
                <div className="min-w-0">
                  <p className="text-[11px] font-medium text-zinc-500 dark:text-zinc-400">
                    {card.label}
                  </p>
                  <p className="mt-1.5 font-mono text-xl font-bold tracking-tight text-zinc-950 dark:text-white">
                    {card.value}
                  </p>
                  <p className="mt-1 text-[11px] leading-snug text-zinc-400 dark:text-zinc-500">
                    {card.caption}
                  </p>
                </div>
                <div
                  className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border ${card.iconClass}`}
                >
                  <Icon className="h-4 w-4" />
                </div>
              </CardContent>
            </Card>
          </TiltSurface>
        );
      })}
    </section>
  );
}
