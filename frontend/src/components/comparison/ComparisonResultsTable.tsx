import {
  ChevronLeft,
  ChevronRight,
  Eye,
  Loader2,
  Search,
  X,
} from 'lucide-react';
import type {
  ClassificationFilter,
  ComparisonRecord,
  PaginatedComparisonResultsResponse,
} from '../../types/api';
import { cn } from '../../utils/cn';
import { Button } from '../ui/Button';
import { ClassificationBadge } from './ClassificationBadge';

interface ComparisonResultsTableProps {
  data: PaginatedComparisonResultsResponse | null;
  loading: boolean;
  error: string | null;
  classification: ClassificationFilter;
  duplicateOnly: boolean;
  searchQuery: string;
  onClassificationChange: (next: ClassificationFilter) => void;
  onDuplicateOnlyChange: (next: boolean) => void;
  onSearchChange: (next: string) => void;
  onPageChange: (nextPage: number) => void;
  onSelectRecord: (record: ComparisonRecord) => void;
}

const FILTER_TABS: Array<{ key: ClassificationFilter; label: string }> = [
  { key: 'ALL', label: 'All' },
  { key: 'CHANGED', label: 'Changed' },
  { key: 'MISSING', label: 'Missing' },
  { key: 'NEW', label: 'New' },
  { key: 'MATCHED', label: 'Matched' },
  { key: 'INVALID', label: 'Invalid' },
  { key: 'DUPLICATE', label: 'Duplicates' },
];

export function ComparisonResultsTable({
  data,
  loading,
  error,
  classification,
  duplicateOnly,
  searchQuery,
  onClassificationChange,
  onDuplicateOnlyChange,
  onSearchChange,
  onPageChange,
  onSelectRecord,
}: ComparisonResultsTableProps) {
  return (
    <div className="space-y-4">
      {/* Filter Controls */}
      <div className="flex flex-col gap-3 rounded-2xl border border-zinc-200/90 bg-white p-4 surface-elevated lg:flex-row lg:items-center lg:justify-between dark:border-zinc-800/90 dark:bg-[#0e1015]">
        <div className="flex flex-wrap items-center gap-1.5">
          {FILTER_TABS.map((tab) => (
            <button
              key={tab.key}
              type="button"
              onClick={() => onClassificationChange(tab.key)}
              className={cn(
                'rounded-lg px-3 py-1.5 text-xs font-semibold transition-all cursor-pointer',
                classification === tab.key
                  ? 'bg-gradient-to-r from-red-600 to-rose-600 text-white shadow-xs'
                  : 'bg-zinc-100 text-zinc-600 hover:bg-zinc-200 dark:bg-zinc-900 dark:text-zinc-400 dark:hover:bg-zinc-800 dark:hover:text-zinc-200'
              )}
            >
              {tab.label}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <label className="inline-flex items-center gap-2 text-xs font-medium text-zinc-700 dark:text-zinc-300 cursor-pointer">
            <input
              type="checkbox"
              checked={duplicateOnly}
              onChange={(e) => onDuplicateOnlyChange(e.target.checked)}
              className="h-4 w-4 accent-red-600"
            />
            <span>Duplicates Only</span>
          </label>

          <div className="relative w-full sm:w-72">
            <Search className="pointer-events-none absolute top-1/2 left-3 h-3.5 w-3.5 -translate-y-1/2 text-zinc-400" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => onSearchChange(e.target.value)}
              placeholder="Search keys, values, or reasons..."
              aria-label="Search comparison results"
              className="h-9 w-full rounded-xl border border-zinc-200 bg-zinc-50 pr-8 pl-8 text-xs text-zinc-900 placeholder:text-zinc-400 focus:border-red-500 focus:bg-white focus:outline-none dark:border-zinc-800 dark:bg-zinc-950 dark:text-zinc-100 dark:placeholder:text-zinc-500"
            />
            {searchQuery && (
              <button
                type="button"
                onClick={() => onSearchChange('')}
                aria-label="Clear results search"
                className="absolute top-1/2 right-2.5 -translate-y-1/2 rounded p-0.5 text-zinc-400 hover:text-zinc-700 dark:hover:text-zinc-200 cursor-pointer"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            )}
          </div>
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-red-300 bg-red-50/70 px-4 py-3 text-xs font-medium text-red-700 dark:border-red-500/30 dark:bg-red-500/10 dark:text-red-300">
          {error}
        </div>
      )}

      {/* Results Table */}
      <div className="relative overflow-hidden rounded-2xl border border-zinc-200/90 bg-white surface-elevated dark:border-zinc-800/90 dark:bg-[#0e1015]">
        {loading && (
          <div className="absolute inset-0 z-20 flex items-center justify-center bg-white/70 backdrop-blur-[1px] dark:bg-zinc-950/70">
            <div className="inline-flex items-center gap-2 rounded-full border border-zinc-200 bg-white px-4 py-2 text-xs font-medium text-zinc-700 shadow-sm dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-200">
              <Loader2 className="h-3.5 w-3.5 animate-spin text-red-500" />
              Loading audit records...
            </div>
          </div>
        )}

        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-zinc-200 bg-zinc-50/90 text-[11px] font-semibold uppercase tracking-wider text-zinc-500 dark:border-zinc-800 dark:bg-zinc-950/70 dark:text-zinc-400">
                <th className="px-4 py-3.5">Classification</th>
                <th className="px-4 py-3.5">Identification Key</th>
                <th className="px-4 py-3.5">File A Row</th>
                <th className="px-4 py-3.5">File B Row</th>
                <th className="px-4 py-3.5">Field Differences</th>
                <th className="px-4 py-3.5">Audit Reason</th>
                <th className="px-4 py-3.5 text-right">Inspect</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-zinc-100 dark:divide-zinc-800/80">
              {data && data.items.length > 0 ? (
                data.items.map((rec) => (
                  <tr
                    key={rec.result_id}
                    onClick={() => onSelectRecord(rec)}
                    className="cursor-pointer transition-colors hover:bg-zinc-50/90 dark:hover:bg-zinc-800/35"
                  >
                    <td className="px-4 py-3 whitespace-nowrap">
                      <ClassificationBadge
                        classification={rec.classification}
                        duplicateFlags={rec.duplicate_flags}
                      />
                    </td>
                    <td className="px-4 py-3 font-mono font-semibold text-zinc-950 whitespace-nowrap dark:text-zinc-100">
                      {rec.original_key_display || '—'}
                    </td>
                    <td className="px-4 py-3 font-mono text-zinc-600 whitespace-nowrap dark:text-zinc-400">
                      {rec.file_a_row ? `Row ${rec.file_a_row}` : '—'}
                    </td>
                    <td className="px-4 py-3 font-mono text-zinc-600 whitespace-nowrap dark:text-zinc-400">
                      {rec.file_b_row ? `Row ${rec.file_b_row}` : '—'}
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap">
                      {rec.field_differences.length > 0 ? (
                        <span className="font-mono font-semibold text-amber-700 dark:text-amber-300">
                          {rec.field_differences.length} changed (
                          {rec.field_differences
                            .slice(0, 2)
                            .map((d) => d.field_name)
                            .join(', ')}
                          {rec.field_differences.length > 2 ? '…' : ''})
                        </span>
                      ) : (
                        <span className="text-zinc-400 dark:text-zinc-500">—</span>
                      )}
                    </td>
                    <td className="max-w-sm truncate px-4 py-3 text-zinc-600 dark:text-zinc-400" title={rec.reason}>
                      {rec.reason}
                    </td>
                    <td className="px-4 py-3 text-right whitespace-nowrap">
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        onClick={(e) => {
                          e.stopPropagation();
                          onSelectRecord(rec);
                        }}
                        icon={<Eye className="h-3.5 w-3.5" />}
                      >
                        Audit
                      </Button>
                    </td>
                  </tr>
                ))
              ) : (
                <tr>
                  <td
                    colSpan={7}
                    className="px-6 py-12 text-center text-xs text-zinc-500 dark:text-zinc-400"
                  >
                    {loading
                      ? 'Loading comparison records...'
                      : 'No comparison records match your current filters.'}
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Pagination Footer */}
      {data && (
        <div className="flex flex-wrap items-center justify-between gap-3 text-xs text-zinc-500 dark:text-zinc-400">
          <span>
            Showing page{' '}
            <strong className="text-zinc-900 dark:text-zinc-200">{data.page}</strong> of{' '}
            <strong className="text-zinc-900 dark:text-zinc-200">{data.total_pages}</strong> ·{' '}
            {data.filtered_items.toLocaleString()} matching record(s) (
            {data.total_items.toLocaleString()} total)
          </span>
          <div className="flex items-center gap-2">
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={data.page <= 1 || loading}
              onClick={() => onPageChange(data.page - 1)}
              icon={<ChevronLeft className="h-3.5 w-3.5" />}
            >
              Previous
            </Button>
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={data.page >= data.total_pages || loading}
              onClick={() => onPageChange(data.page + 1)}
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
