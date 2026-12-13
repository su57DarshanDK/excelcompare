import {
  AlertTriangle,
  ArrowRight,
  Check,
  Plus,
  Sparkles,
  Trash2,
} from 'lucide-react';
import type {
  ColumnMapping,
  HeaderColumnInfo,
  MappingSuggestion,
} from '../types/api';
import { Badge } from './ui/Badge';
import { Button } from './ui/Button';

interface ColumnMappingEditorProps {
  headersA: HeaderColumnInfo[];
  headersB: HeaderColumnInfo[];
  mappings: ColumnMapping[];
  pendingConfirmations: MappingSuggestion[];
  onChangeMappings: (next: ColumnMapping[]) => void;
  onConfirmSuggestion: (suggestion: MappingSuggestion) => void;
  onDismissSuggestion: (suggestion: MappingSuggestion) => void;
  onAutoSuggest: () => void;
  loadingSuggestions?: boolean;
}

export function ColumnMappingEditor({
  headersA,
  headersB,
  mappings,
  pendingConfirmations,
  onChangeMappings,
  onConfirmSuggestion,
  onDismissSuggestion,
  onAutoSuggest,
  loadingSuggestions = false,
}: ColumnMappingEditorProps) {
  const mappedSources = new Set(mappings.map((m) => m.source_column));
  const mappedTargets = new Set(mappings.map((m) => m.target_column));

  const unmappedA = headersA.filter((h) => !mappedSources.has(h.key));
  const unmappedB = headersB.filter((h) => !mappedTargets.has(h.key));

  const handleUpdatePair = (
    index: number,
    field: 'source_column' | 'target_column',
    value: string
  ) => {
    const next = mappings.map((item, idx) =>
      idx === index ? { ...item, [field]: value } : item
    );
    onChangeMappings(next);
  };

  const handleRemovePair = (index: number) => {
    onChangeMappings(mappings.filter((_, idx) => idx !== index));
  };

  const handleAddPair = () => {
    const nextSource = unmappedA[0]?.key ?? headersA[0]?.key ?? '';
    const nextTarget = unmappedB[0]?.key ?? headersB[0]?.key ?? '';
    if (!nextSource || !nextTarget) return;
    onChangeMappings([
      ...mappings,
      {
        source_column: nextSource,
        target_column: nextTarget,
        is_identifier: false,
        compare_values: true,
      },
    ]);
  };

  return (
    <div className="space-y-5">
      {/* Action Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-xs text-zinc-500 dark:text-zinc-400">
            Pair each column in <strong>November / File A</strong> with its counterpart in <strong>December / File B</strong>.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={onAutoSuggest}
            disabled={loadingSuggestions}
            icon={<Sparkles className="h-3.5 w-3.5 text-red-500" />}
          >
            {loadingSuggestions ? 'Scanning Headers...' : 'Suggest Normalized Matches'}
          </Button>
          <Button
            type="button"
            variant="secondary"
            size="sm"
            onClick={handleAddPair}
            disabled={headersA.length === 0 || headersB.length === 0}
            icon={<Plus className="h-3.5 w-3.5" />}
          >
            Add Column Pair
          </Button>
        </div>
      </div>

      {/* Ambiguous / Pending Confirmation Suggestions */}
      {pendingConfirmations.length > 0 && (
        <div className="rounded-xl border border-amber-200 bg-amber-50/70 p-4 dark:border-amber-500/25 dark:bg-amber-500/10">
          <div className="flex items-center gap-2 text-xs font-semibold text-amber-900 dark:text-amber-300">
            <AlertTriangle className="h-4 w-4 text-amber-600 dark:text-amber-400" />
            <span>
              Suggestions Requiring Manual Confirmation ({pendingConfirmations.length})
            </span>
          </div>
          <p className="mt-1 text-xs text-amber-800/80 dark:text-amber-300/80">
            These header pairs had partial or ambiguous similarity and were not auto-accepted. Confirm or dismiss each pair:
          </p>

          <div className="mt-3 space-y-2">
            {pendingConfirmations.map((sug) => (
              <div
                key={`${sug.source_column}::${sug.target_column}`}
                className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-amber-200/80 bg-white px-3.5 py-2.5 text-xs dark:border-amber-500/20 dark:bg-zinc-900/90"
              >
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono font-semibold text-zinc-900 dark:text-zinc-100">
                    {sug.source_column}
                  </span>
                  <ArrowRight className="h-3.5 w-3.5 text-zinc-400" />
                  <span className="font-mono font-semibold text-zinc-900 dark:text-zinc-100">
                    {sug.target_column}
                  </span>
                  <Badge tone="amber">{sug.confidence}</Badge>
                  <span className="text-zinc-500 dark:text-zinc-400">{sug.reason}</span>
                </div>
                <div className="flex items-center gap-2">
                  <Button
                    type="button"
                    size="sm"
                    onClick={() => onConfirmSuggestion(sug)}
                    icon={<Check className="h-3.5 w-3.5" />}
                  >
                    Confirm Pair
                  </Button>
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    onClick={() => onDismissSuggestion(sug)}
                  >
                    Dismiss
                  </Button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Active Side-by-Side Mapping Rows */}
      <div className="space-y-2.5">
        {mappings.length === 0 ? (
          <div className="rounded-xl border border-dashed border-zinc-300 bg-zinc-50/70 px-6 py-8 text-center text-xs text-zinc-500 dark:border-zinc-700 dark:bg-zinc-950/50 dark:text-zinc-400">
            No column pairs mapped yet. Click <strong>Suggest Normalized Matches</strong> or <strong>Add Column Pair</strong> to map headers between File A and File B.
          </div>
        ) : (
          mappings.map((mapping, idx) => {
            const sourceDup =
              mappings.filter((m) => m.source_column === mapping.source_column).length > 1;
            const targetDup =
              mappings.filter((m) => m.target_column === mapping.target_column).length > 1;

            return (
              <div
                key={`map-row-${idx}`}
                className="grid grid-cols-1 items-center gap-3 rounded-xl border border-zinc-200/90 bg-zinc-50/70 p-3 md:grid-cols-12 dark:border-zinc-800 dark:bg-zinc-950/60"
              >
                <div className="md:col-span-5">
                  <label className="mb-1 block font-mono text-[10px] font-semibold uppercase tracking-wider text-zinc-500">
                    November / File A Column
                  </label>
                  <select
                    value={mapping.source_column}
                    onChange={(e) => handleUpdatePair(idx, 'source_column', e.target.value)}
                    aria-label={`Mapping ${idx + 1} File A column`}
                    className="h-9 w-full rounded-lg border border-zinc-200 bg-white px-3 text-xs font-medium text-zinc-900 focus:border-red-500 focus:outline-none dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-100"
                  >
                    {headersA.map((col) => (
                      <option key={col.key} value={col.key}>
                        {col.key}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="hidden justify-center pt-4 md:col-span-1 md:flex">
                  <ArrowRight className="h-4 w-4 text-red-500" />
                </div>

                <div className="md:col-span-5">
                  <label className="mb-1 block font-mono text-[10px] font-semibold uppercase tracking-wider text-zinc-500">
                    December / File B Column
                  </label>
                  <select
                    value={mapping.target_column}
                    onChange={(e) => handleUpdatePair(idx, 'target_column', e.target.value)}
                    aria-label={`Mapping ${idx + 1} File B column`}
                    className="h-9 w-full rounded-lg border border-zinc-200 bg-white px-3 text-xs font-medium text-zinc-900 focus:border-red-500 focus:outline-none dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-100"
                  >
                    {headersB.map((col) => (
                      <option key={col.key} value={col.key}>
                        {col.key}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="flex items-center justify-end gap-2 pt-4 md:col-span-1">
                  <button
                    type="button"
                    onClick={() => handleRemovePair(idx)}
                    aria-label={`Remove mapping ${mapping.source_column}`}
                    className="rounded-lg p-2 text-zinc-400 transition-colors hover:bg-red-50 hover:text-red-600 dark:hover:bg-red-500/10 dark:hover:text-rose-400 cursor-pointer"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>

                {(sourceDup || targetDup) && (
                  <p className="text-[11px] font-medium text-red-600 md:col-span-12 dark:text-rose-400">
                    Duplicate column selection detected — each File A and File B column can only be mapped once.
                  </p>
                )}
              </div>
            );
          })
        )}
      </div>

      {/* Unmapped Column Warnings */}
      {(unmappedA.length > 0 || unmappedB.length > 0) && (
        <div className="grid grid-cols-1 gap-3 rounded-xl border border-zinc-200/80 bg-zinc-50/70 p-4 text-xs md:grid-cols-2 dark:border-zinc-800 dark:bg-zinc-950/50">
          <div>
            <p className="font-semibold text-zinc-700 dark:text-zinc-300">
              Unmapped File A Columns ({unmappedA.length})
            </p>
            <p className="mt-1 font-mono text-[11px] text-zinc-500 dark:text-zinc-400">
              {unmappedA.length > 0
                ? unmappedA.map((c) => c.key).join(', ')
                : 'All File A columns mapped'}
            </p>
          </div>
          <div>
            <p className="font-semibold text-zinc-700 dark:text-zinc-300">
              Unmapped File B Columns ({unmappedB.length})
            </p>
            <p className="mt-1 font-mono text-[11px] text-zinc-500 dark:text-zinc-400">
              {unmappedB.length > 0
                ? unmappedB.map((c) => c.key).join(', ')
                : 'All File B columns mapped'}
            </p>
          </div>
        </div>
      )}
    </div>
  );
}
