import { useEffect } from 'react';
import { FileSpreadsheet, KeyRound, X } from 'lucide-react';
import type { ComparisonRecord } from '../../types/api';
import { Badge } from '../ui/Badge';
import { ClassificationBadge } from './ClassificationBadge';
import { FieldDifferenceViewer } from './FieldDifferenceViewer';

interface RecordAuditDrawerProps {
  record: ComparisonRecord | null;
  onClose: () => void;
}

export function RecordAuditDrawer({ record, onClose }: RecordAuditDrawerProps) {
  useEffect(() => {
    if (!record) return;
    const handleKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', handleKey);
    return () => window.removeEventListener('keydown', handleKey);
  }, [onClose, record]);

  if (!record) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-zinc-950/60 backdrop-blur-xs"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
      aria-label="Record Audit Trail"
    >
      <div
        onClick={(e) => e.stopPropagation()}
        className="flex h-full w-full max-w-3xl flex-col border-l border-zinc-200 bg-white shadow-2xl dark:border-zinc-800 dark:bg-[#0a0b0f]"
      >
        {/* Header */}
        <div className="flex items-start justify-between gap-4 border-b border-zinc-200 px-6 py-4 dark:border-zinc-800">
          <div className="space-y-1.5">
            <div className="flex flex-wrap items-center gap-2">
              <ClassificationBadge
                classification={record.classification}
                duplicateFlags={record.duplicate_flags}
              />
              <Badge tone="neutral">{record.matching_relationship}</Badge>
            </div>
            <h2 className="font-display text-lg font-bold text-zinc-950 dark:text-white">
              Audit Trail ·{' '}
              <span className="font-mono text-red-600 dark:text-rose-400">
                {record.original_key_display || '<invalid key>'}
              </span>
            </h2>
            <p className="font-mono text-[11px] text-zinc-400">
              Result ID: {record.result_id}
            </p>
          </div>

          <button
            type="button"
            onClick={onClose}
            aria-label="Close audit drawer"
            className="rounded-lg p-2 text-zinc-500 hover:bg-zinc-100 hover:text-zinc-900 dark:text-zinc-400 dark:hover:bg-zinc-800 dark:hover:text-white cursor-pointer"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 space-y-6 overflow-y-auto px-6 py-6">
          {/* Reason & Provenance */}
          <div className="rounded-xl border border-zinc-200/80 bg-zinc-50/80 p-4 text-xs dark:border-zinc-800 dark:bg-zinc-950/60">
            <p className="font-semibold text-zinc-900 dark:text-zinc-100">
              Classification Explanation
            </p>
            <p className="mt-1 leading-relaxed text-zinc-600 dark:text-zinc-300">
              {record.reason}
            </p>
          </div>

          {/* Identification Metadata */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div className="rounded-xl border border-zinc-200/80 p-4 text-xs dark:border-zinc-800">
              <div className="flex items-center gap-2 font-semibold text-zinc-900 dark:text-zinc-100">
                <KeyRound className="h-3.5 w-3.5 text-red-500" />
                <span>Original Key Components</span>
              </div>
              <dl className="mt-2 space-y-1 font-mono">
                {Object.entries(record.original_key).map(([k, v]) => (
                  <div key={k} className="flex justify-between gap-2">
                    <dt className="text-zinc-500">{k}:</dt>
                    <dd className="text-zinc-900 dark:text-zinc-100">
                      {v === '' ? '<blank>' : v}
                    </dd>
                  </div>
                ))}
              </dl>
            </div>

            <div className="rounded-xl border border-zinc-200/80 p-4 text-xs dark:border-zinc-800">
              <div className="flex items-center gap-2 font-semibold text-zinc-900 dark:text-zinc-100">
                <FileSpreadsheet className="h-3.5 w-3.5 text-red-500" />
                <span>Excel Source References</span>
              </div>
              <dl className="mt-2 space-y-1 font-mono text-[11px]">
                <div className="flex justify-between gap-2">
                  <dt className="text-zinc-500">File A Sheet / Row:</dt>
                  <dd className="text-zinc-900 dark:text-zinc-100">
                    {record.file_a_sheet
                      ? `${record.file_a_sheet} · Row ${record.file_a_row}`
                      : '—'}
                  </dd>
                </div>
                <div className="flex justify-between gap-2">
                  <dt className="text-zinc-500">File B Sheet / Row:</dt>
                  <dd className="text-zinc-900 dark:text-zinc-100">
                    {record.file_b_sheet
                      ? `${record.file_b_sheet} · Row ${record.file_b_row}`
                      : '—'}
                  </dd>
                </div>
                <div className="flex justify-between gap-2">
                  <dt className="text-zinc-500">Normalized Key:</dt>
                  <dd className="truncate text-zinc-700 dark:text-zinc-300" title={record.normalized_key ?? ''}>
                    {record.normalized_key ?? '<invalid>'}
                  </dd>
                </div>
              </dl>
            </div>
          </div>

          {/* Field-Level Diffs */}
          <FieldDifferenceViewer differences={record.field_differences} />

          {/* Original Source Row Snapshots */}
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {[
              {
                title: 'Original File A Row Data',
                rowNum: record.file_a_row,
                sheet: record.file_a_sheet,
                data: record.file_a_original,
              },
              {
                title: 'Original File B Row Data',
                rowNum: record.file_b_row,
                sheet: record.file_b_sheet,
                data: record.file_b_original,
              },
            ].map((side) => (
              <div
                key={side.title}
                className="overflow-hidden rounded-xl border border-zinc-200/90 dark:border-zinc-800"
              >
                <div className="border-b border-zinc-200/80 bg-zinc-50 px-4 py-2.5 text-xs font-semibold text-zinc-900 dark:border-zinc-800 dark:bg-zinc-900/70 dark:text-zinc-100">
                  {side.title} {side.rowNum ? `(Row ${side.rowNum})` : ''}
                </div>
                {side.data ? (
                  <dl className="divide-y divide-zinc-100 text-xs dark:divide-zinc-800/70">
                    {Object.entries(side.data).map(([col, val]) => (
                      <div
                        key={col}
                        className="flex items-start justify-between gap-3 px-4 py-2"
                      >
                        <dt className="font-medium text-zinc-500 dark:text-zinc-400">
                          {col}
                        </dt>
                        <dd className="text-right font-mono text-zinc-900 dark:text-zinc-100">
                          {val === '' ? (
                            <span className="italic text-zinc-400">empty</span>
                          ) : (
                            val
                          )}
                        </dd>
                      </div>
                    ))}
                  </dl>
                ) : (
                  <p className="px-4 py-6 text-center text-xs text-zinc-400">
                    No row on this side
                  </p>
                )}
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
