import {
  AlertTriangle,
  ChevronLeft,
  ChevronRight,
  Loader2,
  Search,
  Table2,
  X,
} from 'lucide-react';
import type { WorksheetPreviewResponse } from '../types/api';
import { Badge } from './ui/Badge';
import { Button } from './ui/Button';

interface WorkbookPreviewTableProps {
  preview: WorksheetPreviewResponse | null;
  loading: boolean;
  error: string | null;
  searchQuery: string;
  onSearchChange: (value: string) => void;
  onPageChange: (nextPage: number) => void;
}

export function WorkbookPreviewTable({
  preview,
  loading,
  error,
  searchQuery,
  onSearchChange,
  onPageChange,
}: WorkbookPreviewTableProps) {
  return (
    <div className="space-y-4">
      {/* Toolbar: Metrics + Search */}
      <div className="flex flex-col justify-between gap-3 rounded-xl border border-zinc-200/80 bg-zinc-50/90 px-4 py-3 sm:flex-row sm:items-center dark:border-zinc-800 dark:bg-zinc-950/60">
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <span className="inline-flex items-center gap-1.5 font-semibold text-zinc-900 dark:text-zinc-100">
            <Table2 className="h-4 w-4 text-red-500" />
            <span>{preview?.sheet_name ?? 'Worksheet'}</span>
          </span>
          {preview && (
            <>
              <Badge tone="neutral">
                {preview.total_records.toLocaleString()} record
                {preview.total_records === 1 ? '' : 's'}
              </Badge>
              <Badge tone="neutral">
                {preview.total_columns} column{preview.total_columns === 1 ? '' : 's'}
              </Badge>
              {searchQuery.trim() && (
                <Badge tone="crimson">
                  {preview.filtered_records} matched filter
                </Badge>
              )}
            </>
          )}
        </div>

        <div className="relative w-full sm:w-72">
          <Search className="pointer-events-none absolute top-1/2 left-3 h-3.5 w-3.5 -translate-y-1/2 text-zinc-400" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => onSearchChange(e.target.value)}
            placeholder="Search rows in preview..."
            aria-label="Search preview records"
            className="h-8 w-full rounded-lg border border-zinc-200 bg-white pr-8 pl-8 text-xs text-zinc-900 placeholder:text-zinc-400 focus:border-red-500 focus:outline-none dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-100 dark:placeholder:text-zinc-500"
          />
          {searchQuery && (
            <button
              type="button"
              onClick={() => onSearchChange('')}
              aria-label="Clear preview search"
              className="absolute top-1/2 right-2 -translate-y-1/2 rounded p-0.5 text-zinc-400 hover:text-zinc-700 dark:hover:text-zinc-200 cursor-pointer"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          )}
        </div>
      </div>

      {/* Warnings */}
      {preview && preview.warnings.length > 0 && (
        <div className="flex items-start gap-2.5 rounded-xl border border-amber-200/80 bg-amber-50/70 px-4 py-3 text-xs text-amber-900 dark:border-amber-500/25 dark:bg-amber-500/10 dark:text-amber-300">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600 dark:text-amber-400" />
          <div className="space-y-0.5">
            {preview.warnings.map((warn) => (
              <p key={warn}>{warn}</p>
            ))}
          </div>
        </div>
      )}

      {/* Error State */}
      {error && (
        <div className="rounded-xl border border-red-300 bg-red-50/70 px-4 py-3 text-xs font-medium text-red-700 dark:border-red-500/30 dark:bg-red-500/10 dark:text-red-300">
          {error}
        </div>
      )}

      {/* Table Surface */}
      <div className="relative overflow-hidden rounded-xl border border-zinc-200/90 bg-white dark:border-zinc-800 dark:bg-[#0b0d12]">
        {loading && (
          <div className="absolute inset-0 z-20 flex items-center justify-center bg-white/70 backdrop-blur-[1px] dark:bg-zinc-950/70">
            <div className="inline-flex items-center gap-2 rounded-full border border-zinc-200 bg-white px-4 py-2 text-xs font-medium text-zinc-700 shadow-sm dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-200">
              <Loader2 className="h-3.5 w-3.5 animate-spin text-red-500" />
              Loading worksheet rows...
            </div>
          </div>
        )}

        <div className="max-h-[430px] overflow-auto">
          <table className="w-full border-collapse text-left text-xs">
            <thead className="sticky top-0 z-10">
              <tr className="border-b-2 border-zinc-200 bg-zinc-100/95 text-[11px] font-semibold uppercase tracking-wider text-zinc-700 backdrop-blur-sm dark:border-zinc-700 dark:bg-zinc-900/95 dark:text-zinc-200">
                <th className="sticky left-0 z-20 w-16 border-r border-zinc-200 bg-zinc-100 px-3 py-3 text-center font-mono text-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-400">
                  Row #
                </th>
                {preview?.columns.map((col) => (
                  <th
                    key={col.key}
                    className="min-w-[150px] border-r border-zinc-200/80 px-3.5 py-3 whitespace-nowrap dark:border-zinc-800"
                  >
                    <div className="flex items-center gap-1.5">
                      <span>{col.name}</span>
                      {col.is_duplicate && (
                        <Badge tone="amber" className="px-1.5 py-0 text-[10px]">
                          Dup
                        </Badge>
                      )}
                      {col.is_missing_header && (
                        <Badge tone="rose" className="px-1.5 py-0 text-[10px]">
                          Blank Header
                        </Badge>
                      )}
                    </div>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-zinc-100 dark:divide-zinc-800/80">
              {preview && preview.rows.length > 0 ? (
                preview.rows.map((row) => (
                  <tr
                    key={row.row_number}
                    className="transition-colors hover:bg-zinc-50/90 dark:hover:bg-zinc-800/35"
                  >
                    <td className="sticky left-0 border-r border-zinc-200/80 bg-zinc-50/95 px-3 py-2.5 text-center font-mono text-[11px] font-medium text-zinc-500 dark:border-zinc-800 dark:bg-[#0e1016] dark:text-zinc-400">
                      {row.row_number}
                    </td>
                    {preview.columns.map((col) => {
                      const val = row.cells[col.key] ?? '';
                      const isEmpty = val.trim() === '';
                      return (
                        <td
                          key={col.key}
                          className="border-r border-zinc-100 px-3.5 py-2.5 font-mono text-[12px] whitespace-nowrap dark:border-zinc-800/60"
                        >
                          {isEmpty ? (
                            <span className="inline-block rounded bg-zinc-100 px-1.5 py-0.5 font-sans text-[10px] italic text-zinc-400 dark:bg-zinc-800/70 dark:text-zinc-500">
                              empty
                            </span>
                          ) : (
                            <span className="text-zinc-900 dark:text-zinc-100">{val}</span>
                          )}
                        </td>
                      );
                    })}
                  </tr>
                ))
              ) : (
                <tr>
                  <td
                    colSpan={Math.max(2, (preview?.columns.length ?? 0) + 1)}
                    className="px-6 py-10 text-center text-xs text-zinc-500 dark:text-zinc-400"
                  >
                    {loading
                      ? 'Reading workbook...'
                      : searchQuery.trim()
                        ? 'No records match your preview search query.'
                        : 'No populated data rows found in this worksheet.'}
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Pagination Bar */}
      {preview && (
        <div className="flex flex-wrap items-center justify-between gap-3 text-xs text-zinc-500 dark:text-zinc-400">
          <span>
            Showing page <strong className="text-zinc-900 dark:text-zinc-200">{preview.page}</strong> of{' '}
            <strong className="text-zinc-900 dark:text-zinc-200">{preview.total_pages}</strong> ({preview.page_size} rows/page)
          </span>
          <div className="flex items-center gap-2">
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={preview.page <= 1 || loading}
              onClick={() => onPageChange(preview.page - 1)}
              icon={<ChevronLeft className="h-3.5 w-3.5" />}
            >
              Previous
            </Button>
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={preview.page >= preview.total_pages || loading}
              onClick={() => onPageChange(preview.page + 1)}
            >
              Next
              <ChevronRight className="h-3.5 w-3.5" />
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
