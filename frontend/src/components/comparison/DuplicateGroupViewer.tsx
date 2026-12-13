import { CopyCheck } from 'lucide-react';
import type { DuplicateGroupInfo } from '../../types/api';
import { Badge } from '../ui/Badge';
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '../ui/Card';

interface DuplicateGroupViewerProps {
  groups: DuplicateGroupInfo[];
  onFilterByKey?: (keyDisplay: string) => void;
}

export function DuplicateGroupViewer({
  groups,
  onFilterByKey,
}: DuplicateGroupViewerProps) {
  return (
    <Card>
      <CardHeader>
        <div>
          <CardTitle>Duplicate Identification Groups ({groups.length})</CardTitle>
          <CardDescription>
            Keys appearing multiple times in File A and/or File B. Excess unpaired rows are preserved and classified orthogonally.
          </CardDescription>
        </div>
        <Badge tone={groups.length > 0 ? 'amber' : 'emerald'}>
          {groups.length > 0 ? `${groups.length} Duplicate Group(s)` : 'No Duplicates'}
        </Badge>
      </CardHeader>
      <CardContent>
        {groups.length === 0 ? (
          <p className="text-xs text-zinc-500 dark:text-zinc-400">
            Every valid identification key appeared at most once per workbook.
          </p>
        ) : (
          <div className="max-h-80 space-y-2.5 overflow-y-auto pr-1">
            {groups.map((grp) => (
              <div
                key={grp.duplicate_group_id}
                className="flex flex-col justify-between gap-3 rounded-xl border border-amber-200/80 bg-amber-50/50 p-3.5 text-xs sm:flex-row sm:items-center dark:border-amber-500/20 dark:bg-amber-500/8"
              >
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <CopyCheck className="h-3.5 w-3.5 text-amber-600 dark:text-amber-400" />
                    <span className="font-mono font-semibold text-zinc-950 dark:text-zinc-100">
                      {grp.original_key_display}
                    </span>
                    <Badge tone="neutral">
                      File A: {grp.file_a_count} (rows {grp.file_a_rows.join(', ') || '—'})
                    </Badge>
                    <Badge tone="neutral">
                      File B: {grp.file_b_count} (rows {grp.file_b_rows.join(', ') || '—'})
                    </Badge>
                  </div>
                  <p className="text-zinc-600 dark:text-zinc-300">{grp.summary}</p>
                </div>

                {onFilterByKey && (
                  <button
                    type="button"
                    onClick={() => onFilterByKey(grp.original_key_display)}
                    className="shrink-0 rounded-lg border border-amber-300/80 bg-white px-3 py-1.5 text-[11px] font-semibold text-amber-800 hover:bg-amber-50 dark:border-amber-500/30 dark:bg-zinc-900 dark:text-amber-300 dark:hover:bg-zinc-800 cursor-pointer"
                  >
                    Filter Rows
                  </button>
                )}
              </div>
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
