import { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  AlertCircle,
  ArrowUpDown,
  ChevronLeft,
  ChevronRight,
  FileSpreadsheet,
  FileText,
  Loader2,
  Printer,
  RotateCcw,
  Search,
  Trash2,
  X,
} from 'lucide-react';
import {
  deleteComparisonColumn,
  deleteComparisonResultRow,
  downloadComparisonPdf,
  downloadComparisonXlsx,
  exportStatelessPdf,
  exportStatelessXlsx,
  getComparisonResults,
  restoreComparisonColumn,
  restoreComparisonResultRow,
} from '../services/workspaceService';
import { PRINT_REPORT_FALLBACK_KEY } from '../pages/PrintReportPage';
import type {
  ComparisonRecord,
  ComparisonSummary,
  ComparisonSummaryResponse,
  PaginatedComparisonResultsResponse,
  PrintReportDataResponse,
} from '../types/api';
import { cn } from '../utils/cn';
import { Badge } from './ui/Badge';
import { Button } from './ui/Button';
import { Card, CardContent } from './ui/Card';

interface MissingRecordsViewProps {
  workspaceId: string;
  comparison: ComparisonSummaryResponse;
  identifierColumn: string;
  file1Name: string;
  file2Name: string;
  initialMissingRecords?: ComparisonRecord[];
  initialColumns?: string[];
  onSummaryChange: (nextSummary: ComparisonSummary) => void;
}

function triggerBrowserDownload(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function MissingRecordsView({
  workspaceId,
  comparison,
  identifierColumn,
  file1Name,
  file2Name,
  initialMissingRecords,
  initialColumns,
  onSummaryChange,
}: MissingRecordsViewProps) {
  const isStateless = initialMissingRecords !== undefined;
  const navigate = useNavigate();
  const { comparison_id: comparisonId, summary } = comparison;

  const [searchQuery, setSearchQuery] = useState('');
  const [sortBy, setSortBy] = useState<string>('');
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('asc');
  const [page, setPage] = useState(1);

  const [statelessRecords, setStatelessRecords] = useState<ComparisonRecord[]>(
    () => initialMissingRecords ?? []
  );
  const [deletedRowEntries, setDeletedRowEntries] = useState<
    Record<string, { index: number; record: ComparisonRecord }>
  >({});
  const [visibleColumns, setVisibleColumns] = useState<string[]>(() => {
    if (initialColumns && initialColumns.length > 0) return initialColumns;
    const cols: string[] = [];
    const seen = new Set<string>();
    for (const rec of initialMissingRecords ?? []) {
      if (!rec.file_a_original) continue;
      for (const k of Object.keys(rec.file_a_original)) {
        if (!seen.has(k)) {
          seen.add(k);
          cols.push(k);
        }
      }
    }
    if (identifierColumn && seen.has(identifierColumn)) {
      return [identifierColumn, ...cols.filter((c) => c !== identifierColumn)];
    }
    return cols;
  });
  const [deletedColumnsMap, setDeletedColumnsMap] = useState<
    Record<string, { index: number }>
  >({});

  const [resultsData, setResultsData] =
    useState<PaginatedComparisonResultsResponse | null>(null);
  const [loading, setLoading] = useState(!isStateless);
  const [error, setError] = useState<string | null>(null);

  const [exportingKind, setExportingKind] = useState<'xlsx' | 'pdf' | null>(null);
  const [exportError, setExportError] = useState<string | null>(null);

  const [confirmDeleteRec, setConfirmDeleteRec] = useState<ComparisonRecord | null>(null);
  const [mutatingRowId, setMutatingRowId] = useState<string | null>(null);
  const [lastDeleted, setLastDeleted] = useState<{
    resultId: string;
    keyDisplay: string;
    fileARow: number | null;
  } | null>(null);

  const [selectedDeleteCol, setSelectedDeleteCol] = useState<string>('');
  const [confirmDeleteCol, setConfirmDeleteCol] = useState<string | null>(null);
  const [mutatingCol, setMutatingCol] = useState<string | null>(null);
  const [lastDeletedCol, setLastDeletedCol] = useState<string | null>(null);

  const pageSize = 50;

  useEffect(() => {
    if (!isStateless) return;
    setStatelessRecords(initialMissingRecords ?? []);
    setDeletedRowEntries({});
    setDeletedColumnsMap({});
    setLastDeleted(null);
    setLastDeletedCol(null);
    setPage(1);
    setSearchQuery('');
    setSortBy('');
    setSortDir('asc');

    if (initialColumns && initialColumns.length > 0) {
      setVisibleColumns(initialColumns);
    } else {
      const cols: string[] = [];
      const seen = new Set<string>();
      for (const rec of initialMissingRecords ?? []) {
        if (!rec.file_a_original) continue;
        for (const k of Object.keys(rec.file_a_original)) {
          if (!seen.has(k)) {
            seen.add(k);
            cols.push(k);
          }
        }
      }
      setVisibleColumns(
        identifierColumn && seen.has(identifierColumn)
          ? [identifierColumn, ...cols.filter((c) => c !== identifierColumn)]
          : cols
      );
    }
  }, [isStateless, comparisonId, initialMissingRecords, initialColumns, identifierColumn]);

  const fetchMissingRecords = useCallback(async () => {
    if (isStateless) return;
    setLoading(true);
    setError(null);
    try {
      const res = await getComparisonResults(workspaceId, comparisonId, {
        classification: 'MISSING',
        search: searchQuery,
        sortBy: sortBy || undefined,
        sortDir: sortBy ? sortDir : undefined,
        page,
        pageSize,
      });
      setResultsData(res);
      if (res.page !== page) {
        setPage(res.page);
      }
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Failed to load missing records.'
      );
    } finally {
      setLoading(false);
    }
  }, [isStateless, workspaceId, comparisonId, searchQuery, sortBy, sortDir, page]);

  useEffect(() => {
    if (!isStateless) {
      void fetchMissingRecords();
    }
  }, [isStateless, fetchMissingRecords]);

  const statelessOrderedCols = useMemo(() => {
    if (!isStateless) return [];
    if (identifierColumn && visibleColumns.includes(identifierColumn)) {
      return [
        identifierColumn,
        ...visibleColumns.filter((c) => c !== identifierColumn),
      ];
    }
    return visibleColumns;
  }, [isStateless, visibleColumns, identifierColumn]);

  const statelessFilteredSortedRecords = useMemo(() => {
    if (!isStateless) return [];
    const term = searchQuery.trim().toLowerCase();
    const filtered = statelessRecords.filter((rec) => {
      if (!term) return true;
      if (
        rec.original_key_display.toLowerCase().includes(term) ||
        rec.reason.toLowerCase().includes(term)
      ) {
        return true;
      }
      if (rec.file_a_original) {
        for (const col of statelessOrderedCols) {
          const v = rec.file_a_original[col];
          if (v !== undefined && String(v).toLowerCase().includes(term)) {
            return true;
          }
        }
      }
      return false;
    });

    const sorted = [...filtered];
    if (sortBy === 'file_a_row') {
      sorted.sort((a, b) => {
        const cmp = (a.file_a_row ?? 0) - (b.file_a_row ?? 0);
        return sortDir === 'desc' ? -cmp : cmp;
      });
    } else if (sortBy) {
      sorted.sort((a, b) => {
        const va = String(a.file_a_original?.[sortBy] ?? '');
        const vb = String(b.file_a_original?.[sortBy] ?? '');
        const cmp = va.localeCompare(vb, undefined, {
          numeric: true,
          sensitivity: 'base',
        });
        return sortDir === 'desc' ? -cmp : cmp;
      });
    }

    return sorted.map((rec, idx) => ({
      ...rec,
      sl_no: idx + 1,
      file_a_original: rec.file_a_original
        ? Object.fromEntries(
            statelessOrderedCols
              .filter((c) => c in rec.file_a_original!)
              .map((c) => [c, rec.file_a_original![c]])
          )
        : null,
    }));
  }, [
    isStateless,
    statelessRecords,
    statelessOrderedCols,
    searchQuery,
    sortBy,
    sortDir,
  ]);

  const effectiveResultsData = useMemo<PaginatedComparisonResultsResponse | null>(() => {
    if (!isStateless) return resultsData;
    const total = statelessFilteredSortedRecords.length;
    const totalPages = Math.max(1, Math.ceil(total / pageSize));
    const safePage = Math.min(page, totalPages);
    const start = (safePage - 1) * pageSize;
    return {
      comparison_id: comparisonId,
      workspace_id: workspaceId,
      page: safePage,
      page_size: pageSize,
      total_items: statelessRecords.length,
      filtered_items: total,
      total_pages: totalPages,
      items: statelessFilteredSortedRecords.slice(start, start + pageSize),
    };
  }, [
    isStateless,
    resultsData,
    statelessFilteredSortedRecords,
    statelessRecords.length,
    comparisonId,
    workspaceId,
    page,
  ]);

  const items = effectiveResultsData?.items ?? [];

  // Preserve strict File A column order:
  // 1. SL No. | 2. File A Row No. | 3. Original identification column | 4+. Remaining File A columns
  const orderedFileACols = useMemo(() => {
    if (isStateless) {
      return statelessOrderedCols;
    }
    const rawCols: string[] = [];
    const seen = new Set<string>();
    for (const rec of items) {
      if (!rec.file_a_original) continue;
      for (const k of Object.keys(rec.file_a_original)) {
        if (!seen.has(k)) {
          seen.add(k);
          rawCols.push(k);
        }
      }
    }
    if (identifierColumn && seen.has(identifierColumn)) {
      return [identifierColumn, ...rawCols.filter((c) => c !== identifierColumn)];
    }
    return rawCols;
  }, [isStateless, statelessOrderedCols, items, identifierColumn]);

  useEffect(() => {
    if (orderedFileACols.length === 0) {
      setSelectedDeleteCol('');
      return;
    }
    if (!orderedFileACols.includes(selectedDeleteCol)) {
      const preferred =
        orderedFileACols.find((c) => c !== identifierColumn) ?? orderedFileACols[0];
      setSelectedDeleteCol(preferred);
    }
  }, [orderedFileACols, selectedDeleteCol, identifierColumn]);

  const handleSort = (columnKey: string) => {
    if (sortBy === columnKey) {
      setSortDir((prev) => (prev === 'asc' ? 'desc' : 'asc'));
    } else {
      setSortBy(columnKey);
      setSortDir('asc');
    }
    setPage(1);
  };

  const handleConfirmDelete = async () => {
    if (!confirmDeleteRec) return;
    const target = confirmDeleteRec;

    if (isStateless) {
      const idx = statelessRecords.findIndex((r) => r.result_id === target.result_id);
      if (idx === -1) {
        setConfirmDeleteRec(null);
        return;
      }
      const originalRecord = statelessRecords[idx];
      const nextRecords = [
        ...statelessRecords.slice(0, idx),
        ...statelessRecords.slice(idx + 1),
      ];
      setStatelessRecords(nextRecords);
      setDeletedRowEntries((prev) => ({
        ...prev,
        [target.result_id]: { index: idx, record: originalRecord },
      }));
      setConfirmDeleteRec(null);
      setLastDeleted({
        resultId: target.result_id,
        keyDisplay: target.original_key_display || '(Blank)',
        fileARow: target.file_a_row,
      });
      onSummaryChange({
        ...summary,
        missing_records: nextRecords.length,
      });
      return;
    }

    setMutatingRowId(target.result_id);
    setError(null);
    try {
      const mutation = await deleteComparisonResultRow(
        workspaceId,
        comparisonId,
        target.result_id
      );
      setConfirmDeleteRec(null);
      setLastDeleted({
        resultId: target.result_id,
        keyDisplay: target.original_key_display || '(Blank)',
        fileARow: target.file_a_row,
      });
      onSummaryChange(mutation.summary);
      await fetchMissingRecords();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to delete row.');
      setConfirmDeleteRec(null);
    } finally {
      setMutatingRowId(null);
    }
  };

  const handleUndoDelete = async () => {
    if (!lastDeleted) return;

    if (isStateless) {
      const entry = deletedRowEntries[lastDeleted.resultId];
      if (!entry) return;
      if (statelessRecords.some((r) => r.result_id === lastDeleted.resultId)) {
        setLastDeleted(null);
        return;
      }
      const insertIdx = Math.max(0, Math.min(entry.index, statelessRecords.length));
      const nextRecords = [
        ...statelessRecords.slice(0, insertIdx),
        entry.record,
        ...statelessRecords.slice(insertIdx),
      ];
      setStatelessRecords(nextRecords);
      setDeletedRowEntries((prev) => {
        const copy = { ...prev };
        delete copy[lastDeleted.resultId];
        return copy;
      });
      setLastDeleted(null);
      onSummaryChange({
        ...summary,
        missing_records: nextRecords.length,
      });
      return;
    }

    setMutatingRowId(lastDeleted.resultId);
    setError(null);
    try {
      const mutation = await restoreComparisonResultRow(
        workspaceId,
        comparisonId,
        lastDeleted.resultId
      );
      setLastDeleted(null);
      onSummaryChange(mutation.summary);
      await fetchMissingRecords();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to undo deletion.');
    } finally {
      setMutatingRowId(null);
    }
  };

  const handleConfirmDeleteColumn = async () => {
    if (!confirmDeleteCol) return;
    const targetCol = confirmDeleteCol;

    if (isStateless) {
      const normalized = targetCol.trim().toLowerCase().replace(/[\s_.]+/g, ' ').trim();
      if (normalized === 'sl no' || normalized === 'file a row no' || normalized === 'file a row') {
        setError(`Column '${targetCol}' is a protected report column and cannot be deleted.`);
        setConfirmDeleteCol(null);
        return;
      }
      const idx = visibleColumns.indexOf(targetCol);
      if (idx === -1) {
        setConfirmDeleteCol(null);
        return;
      }
      setVisibleColumns((prev) => prev.filter((c) => c !== targetCol));
      setDeletedColumnsMap((prev) => ({ ...prev, [targetCol]: { index: idx } }));
      setConfirmDeleteCol(null);
      setLastDeletedCol(targetCol);
      if (sortBy === targetCol) {
        setSortBy('');
      }
      return;
    }

    setMutatingCol(targetCol);
    setError(null);
    try {
      await deleteComparisonColumn(workspaceId, comparisonId, targetCol);
      setConfirmDeleteCol(null);
      setLastDeletedCol(targetCol);
      if (sortBy === targetCol) {
        setSortBy('');
      }
      await fetchMissingRecords();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to delete column.');
      setConfirmDeleteCol(null);
    } finally {
      setMutatingCol(null);
    }
  };

  const handleUndoDeleteColumn = async () => {
    if (!lastDeletedCol) return;
    const targetCol = lastDeletedCol;

    if (isStateless) {
      const info = deletedColumnsMap[targetCol];
      if (!info) return;
      if (!visibleColumns.includes(targetCol)) {
        const insertIdx = Math.max(0, Math.min(info.index, visibleColumns.length));
        setVisibleColumns((prev) => [
          ...prev.slice(0, insertIdx),
          targetCol,
          ...prev.slice(insertIdx),
        ]);
      }
      setDeletedColumnsMap((prev) => {
        const copy = { ...prev };
        delete copy[targetCol];
        return copy;
      });
      setLastDeletedCol(null);
      return;
    }

    setMutatingCol(targetCol);
    setError(null);
    try {
      await restoreComparisonColumn(workspaceId, comparisonId, targetCol);
      setLastDeletedCol(null);
      await fetchMissingRecords();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to undo column deletion.');
    } finally {
      setMutatingCol(null);
    }
  };

  const handleDownload = async (kind: 'xlsx' | 'pdf') => {
    setExportingKind(kind);
    setExportError(null);
    try {
      if (isStateless) {
        const exportReq = {
          comparison_id: comparisonId,
          workspace_id: workspaceId,
          baseline_filename: file1Name,
          target_filename: file2Name,
          identifier_column: identifierColumn,
          columns: orderedFileACols,
          deleted_columns: Object.keys(deletedColumnsMap),
          summary,
          configuration: {
            ...comparison.configuration,
            column_order: orderedFileACols,
            deleted_columns: Object.keys(deletedColumnsMap),
          },
          field_rules: comparison.field_rules,
          diagnostics: comparison.diagnostics,
          created_at: comparison.created_at,
          algorithm_version: comparison.algorithm_version,
          records: statelessFilteredSortedRecords,
        };
        const { blob, filename } =
          kind === 'xlsx'
            ? await exportStatelessXlsx(exportReq)
            : await exportStatelessPdf(exportReq);
        triggerBrowserDownload(blob, filename);
        return;
      }

      const params = {
        classification: 'MISSING' as const,
        search: searchQuery || undefined,
        sortBy: sortBy || undefined,
        sortDir: sortBy ? sortDir : undefined,
      };
      const { blob, filename } =
        kind === 'xlsx'
          ? await downloadComparisonXlsx(workspaceId, comparisonId, params)
          : await downloadComparisonPdf(workspaceId, comparisonId, params);
      triggerBrowserDownload(blob, filename);
    } catch (err) {
      setExportError(
        err instanceof Error
          ? err.message
          : `Failed to download ${kind.toUpperCase()} report.`
      );
    } finally {
      setExportingKind(null);
    }
  };

  const handlePrint = () => {
    const qs = new URLSearchParams();
    qs.set('classification', 'MISSING');
    if (searchQuery.trim()) qs.set('search', searchQuery.trim());
    if (sortBy) {
      qs.set('sortBy', sortBy);
      qs.set('sortDir', sortDir);
    }
    const targetUrl = `/workspaces/${workspaceId}/comparisons/${comparisonId}/print?${qs.toString()}`;
    if (isStateless) {
      const deletedCols = Object.keys(deletedColumnsMap);
      const printReport: PrintReportDataResponse = {
        title: `${file1Name || 'File A'} vs ${file2Name || 'File B'}`,
        comparison_id: comparisonId,
        workspace_id: workspaceId,
        generated_at: new Date().toISOString(),
        comparison_created_at: comparison.created_at,
        algorithm_version: comparison.algorithm_version,
        baseline_filename: file1Name,
        target_filename: file2Name,
        classification_filter: 'MISSING',
        summary,
        configuration: {
          ...comparison.configuration,
          column_order: orderedFileACols,
          deleted_columns: deletedCols,
        },
        enabled_comparison_fields: [],
        disabled_comparison_fields: comparison.disabled_comparison_fields ?? [],
        field_rules: comparison.field_rules,
        diagnostics: comparison.diagnostics,
        duplicate_groups: comparison.duplicate_groups ?? [],
        records: statelessFilteredSortedRecords.slice(0, 5000),
        total_matching_records: statelessFilteredSortedRecords.length,
        truncated: statelessFilteredSortedRecords.length > 5000,
      };
      try {
        sessionStorage.setItem(PRINT_REPORT_FALLBACK_KEY, JSON.stringify(printReport));
      } catch {
        // Ignore sessionStorage quota issues; navigation state still carries it
      }
      navigate(targetUrl, { state: { printReport } });
      return;
    }
    navigate(targetUrl);
  };

  const foundInBoth = summary.matched_records + summary.changed_records;

  return (
    <section aria-label="Missing Records Results" className="space-y-5 animate-fade-up">
      {/* Summary KPI Row */}
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Card interactive>
          <CardContent className="py-4">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-[#5E676E] dark:text-[#B4BDC3]">
              Total Records in File A
            </p>
            <p className="mt-1 font-mono text-2xl font-bold text-[#171B1D] dark:text-[#F0EEE8]">
              {summary.total_file_a_records.toLocaleString()}
            </p>
            <p className="mt-0.5 truncate text-[11px] text-[#5E676E] dark:text-[#B4BDC3]">{file1Name}</p>
          </CardContent>
        </Card>

        <Card interactive>
          <CardContent className="py-4">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-[#5E676E] dark:text-[#B4BDC3]">
              Total Records in File B
            </p>
            <p className="mt-1 font-mono text-2xl font-bold text-[#171B1D] dark:text-[#F0EEE8]">
              {summary.total_file_b_records.toLocaleString()}
            </p>
            <p className="mt-0.5 truncate text-[11px] text-[#5E676E] dark:text-[#B4BDC3]">{file2Name}</p>
          </CardContent>
        </Card>

        <Card interactive>
          <CardContent className="py-4">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-[#60796A] dark:text-[#B8CBBE]">
              Found in Both Files
            </p>
            <p className="mt-1 font-mono text-2xl font-bold text-[#171B1D] dark:text-[#F0EEE8]">
              {foundInBoth.toLocaleString()}
            </p>
            <p className="mt-0.5 text-[11px] text-[#5E676E] dark:text-[#B4BDC3]">Matched cleanly</p>
          </CardContent>
        </Card>

        <Card
          interactive
          className="border-[#C6AD83]/75 bg-[#FAF8F3] dark:border-[#C6AD83]/50 dark:bg-[#333A3E]/95"
        >
          <CardContent className="py-4">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-[#5B4B30] dark:text-[#DECAA5]">
              Missing from File B
            </p>
            <p className="mt-1 font-mono text-2xl font-bold text-[#171B1D] dark:text-[#F0EEE8]">
              {summary.missing_records.toLocaleString()}
            </p>
            <p className="mt-0.5 text-[11px] text-[#5E676E] dark:text-[#DCE1E4]">
              Present in File A only
            </p>
          </CardContent>
        </Card>
      </div>

      {/* Controls & Download Toolbar */}
      <Card>
        <CardContent className="space-y-4 py-4">
          <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-center">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="font-display text-lg font-bold text-zinc-950 dark:text-white">
                Missing Records (From File A)
              </h2>
              <Badge tone="neutral">
                Matched by <code className="ml-1 font-mono">{identifierColumn}</code>
              </Badge>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <Button
                type="button"
                size="sm"
                onClick={() => void handleDownload('xlsx')}
                disabled={exportingKind !== null}
                icon={
                  exportingKind === 'xlsx' ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <FileSpreadsheet className="h-3.5 w-3.5" />
                  )
                }
              >
                {exportingKind === 'xlsx'
                  ? 'Exporting...'
                  : 'Download Missing Records as Excel'}
              </Button>

              <Button
                type="button"
                variant="secondary"
                size="sm"
                onClick={() => void handleDownload('pdf')}
                disabled={exportingKind !== null}
                icon={
                  exportingKind === 'pdf' ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <FileText className="h-3.5 w-3.5" />
                  )
                }
              >
                {exportingKind === 'pdf'
                  ? 'Generating PDF...'
                  : 'Download Missing Records as PDF'}
              </Button>

              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={handlePrint}
                icon={<Printer className="h-3.5 w-3.5" />}
              >
                Print Results
              </Button>
            </div>
          </div>

          {exportError && (
            <div className="flex items-center gap-2 rounded-xl border-2 border-[#303638] bg-[#F0EEE8] px-3.5 py-2.5 text-xs font-semibold text-[#171B1D] dark:border-[#D9DDE0] dark:bg-[#171B1D]/90 dark:text-[#F0EEE8]">
              <AlertCircle className="h-4 w-4 shrink-0" />
              <span>{exportError}</span>
            </div>
          )}

          {lastDeleted && (
            <div
              role="status"
              className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#A8BBAE] bg-[#E6ECE7]/75 px-4 py-2.5 text-xs text-[#171B1D] dark:border-[#A8BBAE]/45 dark:bg-[#60796A]/22 dark:text-[#F0EEE8]"
            >
              <span>
                Deleted record <strong className="font-mono">{lastDeleted.keyDisplay}</strong>{' '}
                (File A Row {lastDeleted.fileARow ?? '—'}). Original Excel files remain untouched.
              </span>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => void handleUndoDelete()}
                disabled={mutatingRowId === lastDeleted.resultId}
                icon={<RotateCcw className="h-3.5 w-3.5" />}
              >
                Undo Row
              </Button>
            </div>
          )}

          {lastDeletedCol && (
            <div
              role="status"
              className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-dashed border-[#C6AD83] bg-[#FAF8F3] px-4 py-2.5 text-xs text-[#171B1D] dark:border-[#C6AD83]/50 dark:bg-[#303638]/85 dark:text-[#F0EEE8]"
            >
              <span>
                Deleted column <strong className="font-mono">{lastDeletedCol}</strong>{' '}
                from comparison results &amp; exports. Original Excel files remain untouched.
              </span>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => void handleUndoDeleteColumn()}
                disabled={mutatingCol === lastDeletedCol}
                icon={<RotateCcw className="h-3.5 w-3.5" />}
              >
                Undo Column
              </Button>
            </div>
          )}

          <div className="flex flex-col justify-between gap-3 border-t border-[#D9DDE0]/80 pt-3 lg:flex-row lg:items-center dark:border-[#89939A]/25">
            <p className="text-xs text-[#89939A]">
              <strong>SL No.</strong> numbers this report sequentially (1, 2, 3...) and updates automatically on delete, filter, or sort.{' '}
              <strong>File A Row No.</strong> preserves the exact original Excel row.
            </p>

            <div className="flex flex-wrap items-center gap-2.5 shrink-0">
              {orderedFileACols.length > 0 && (
                <div className="flex items-center gap-1.5">
                  <label htmlFor="delete-column-select" className="sr-only">
                    Select column to delete
                  </label>
                  <select
                    id="delete-column-select"
                    aria-label="Select column to delete"
                    value={selectedDeleteCol}
                    onChange={(e) => setSelectedDeleteCol(e.target.value)}
                    className="h-9 rounded-xl border border-[#D9DDE0] bg-[#FAF9F5] px-2.5 text-xs font-medium text-[#171B1D] focus:border-[#60796A] focus:bg-[#FFFFFF] focus:outline-none dark:border-[#89939A]/35 dark:bg-[#171B1D] dark:text-[#F0EEE8] dark:focus:border-[#A8BBAE]"
                  >
                    {orderedFileACols.map((col) => (
                      <option key={col} value={col}>
                        {col}
                      </option>
                    ))}
                  </select>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    disabled={!selectedDeleteCol || mutatingCol !== null}
                    onClick={() => selectedDeleteCol && setConfirmDeleteCol(selectedDeleteCol)}
                    icon={<Trash2 className="h-3.5 w-3.5 text-[#89939A] dark:text-[#D9DDE0]" />}
                    className="border-[#D9DDE0] text-[#303638] hover:border-[#89939A] hover:bg-[#FAF9F5] dark:border-[#89939A]/40 dark:text-[#D9DDE0] dark:hover:bg-[#303638]"
                  >
                    Delete Column
                  </Button>
                </div>
              )}

              <div className="relative w-full sm:w-56">
              <Search className="pointer-events-none absolute top-1/2 left-3 h-3.5 w-3.5 -translate-y-1/2 text-[#89939A]" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => {
                  setSearchQuery(e.target.value);
                  setPage(1);
                }}
                placeholder="Filter missing records..."
                aria-label="Filter missing records"
                className="h-9 w-full rounded-xl border border-[#D9DDE0] bg-[#FAF9F5] pr-8 pl-8 text-xs text-[#171B1D] placeholder:text-[#89939A] focus:border-[#60796A] focus:bg-[#FFFFFF] focus:outline-none dark:border-[#89939A]/35 dark:bg-[#171B1D] dark:text-[#F0EEE8] dark:placeholder:text-[#89939A] dark:focus:border-[#A8BBAE]"
              />
              {searchQuery && (
                <button
                  type="button"
                  onClick={() => {
                    setSearchQuery('');
                    setPage(1);
                  }}
                  aria-label="Clear filter"
                  className="absolute top-1/2 right-2.5 -translate-y-1/2 rounded p-0.5 text-[#89939A] hover:text-[#171B1D] dark:hover:text-[#F0EEE8] cursor-pointer"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              )}
              </div>
            </div>
          </div>
        </CardContent>
      </Card>

      {error && (
        <div className="rounded-xl border-2 border-[#303638] bg-[#F0EEE8] px-4 py-3 text-xs font-semibold text-[#171B1D] dark:border-[#D9DDE0] dark:bg-[#171B1D]/90 dark:text-[#F0EEE8]">
          {error}
        </div>
      )}

      {/* Missing Records Table preserving ALL original File A columns */}
      <div className="relative overflow-hidden rounded-2xl border border-[#D9DDE0] bg-[#FFFFFF]/96 backdrop-blur-md surface-elevated dark:border-[#D9DDE0]/24 dark:bg-[#2E3539]/94">
        {loading && (
          <div className="absolute inset-0 z-20 flex items-center justify-center bg-[#F0EEE8]/75 backdrop-blur-[1px] dark:bg-[#171B1D]/75">
            <div className="inline-flex items-center gap-2 rounded-full border border-[#D9DDE0] bg-[#FFFFFF] px-4 py-2 text-xs font-medium text-[#303638] shadow-sm dark:border-[#89939A]/35 dark:bg-[#303638] dark:text-[#F0EEE8]">
              <Loader2 className="h-3.5 w-3.5 animate-spin text-[#60796A] dark:text-[#A8BBAE]" />
              Loading missing records...
            </div>
          </div>
        )}

        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-[#D9DDE0] bg-[#FAF9F5] text-[11px] font-semibold uppercase tracking-wider text-[#5E676E] dark:border-[#D9DDE0]/20 dark:bg-[#1E2326]/90 dark:text-[#B4BDC3]">
                <th className="whitespace-nowrap px-4 py-3.5 text-right">SL No.</th>
                <th className="whitespace-nowrap px-4 py-3.5 text-right">
                  <button
                    type="button"
                    onClick={() => handleSort('file_a_row')}
                    className="inline-flex items-center gap-1 uppercase hover:text-zinc-900 dark:hover:text-white cursor-pointer"
                  >
                    File A Row No.
                    <ArrowUpDown
                      className={cn(
                        'h-3 w-3',
                        sortBy === 'file_a_row' ? 'text-[#60796A] dark:text-[#A8BBAE]' : 'opacity-50'
                      )}
                    />
                  </button>
                </th>

                {orderedFileACols.map((col) => (
                  <th key={col} className="whitespace-nowrap px-4 py-3.5">
                    <div className="inline-flex items-center gap-1.5">
                      <button
                        type="button"
                        onClick={() => handleSort(col)}
                        className="inline-flex items-center gap-1 uppercase hover:text-[#171B1D] dark:hover:text-[#F0EEE8] cursor-pointer"
                      >
                        {col}
                        <ArrowUpDown
                          className={cn(
                            'h-3 w-3',
                            sortBy === col ? 'text-[#60796A] dark:text-[#A8BBAE]' : 'opacity-50'
                          )}
                        />
                      </button>
                      <button
                        type="button"
                        onClick={() => setConfirmDeleteCol(col)}
                        aria-label={`Delete column ${col}`}
                        title={`Delete column ${col}`}
                        className="rounded p-0.5 text-[#89939A] transition-colors hover:bg-[#FAF8F3] hover:text-[#171B1D] dark:hover:bg-[#303638] dark:hover:text-[#C6AD83] cursor-pointer"
                      >
                        <Trash2 className="h-3 w-3" />
                      </button>
                    </div>
                  </th>
                ))}

                <th className="whitespace-nowrap px-4 py-3.5 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#D9DDE0]/70 dark:divide-[#89939A]/22">
              {items.length === 0 ? (
                <tr>
                  <td
                    colSpan={orderedFileACols.length + 3}
                    className="px-4 py-12 text-center text-xs text-[#89939A]"
                  >
                    {loading
                      ? 'Loading...'
                      : 'No missing records found. Every File A record exists in File B.'}
                  </td>
                </tr>
              ) : (
                items.map((rec, idx) => {
                  const slNo = rec.sl_no ?? (page - 1) * pageSize + idx + 1;
                  const orig = rec.file_a_original || {};

                  return (
                    <tr
                      key={rec.result_id}
                      className="transition-colors hover:bg-[#E6ECE7]/45 dark:hover:bg-[#60796A]/12"
                    >
                      <td className="whitespace-nowrap px-4 py-3 text-right font-mono tabular-nums font-semibold text-[#5E676E] dark:text-[#B4BDC3]">
                        {slNo}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-right font-mono tabular-nums font-semibold text-[#60796A] dark:text-[#A8BBAE]">
                        {rec.file_a_row ?? '—'}
                      </td>

                      {orderedFileACols.map((col, cIdx) => (
                        <td
                          key={`${rec.result_id}-${col}`}
                          className={cn(
                            'whitespace-nowrap px-4 py-3 text-xs',
                            cIdx === 0
                              ? 'font-mono font-semibold text-[#171B1D] dark:text-[#F0EEE8]'
                              : 'text-[#303638] dark:text-[#D9DDE0]'
                          )}
                        >
                          {orig[col] !== undefined && orig[col] !== ''
                            ? orig[col]
                            : '—'}
                        </td>
                      ))}

                      <td className="whitespace-nowrap px-4 py-3 text-right">
                        <Button
                          type="button"
                          variant="ghost"
                          size="sm"
                          disabled={mutatingRowId === rec.result_id}
                          onClick={() => setConfirmDeleteRec(rec)}
                          icon={<Trash2 className="h-3.5 w-3.5 text-[#89939A] dark:text-[#C6AD83]" />}
                          className="text-[#303638] hover:bg-[#FAF8F3] hover:text-[#171B1D] dark:text-[#D9DDE0] dark:hover:bg-[#303638] dark:hover:text-[#F0EEE8]"
                        >
                          Delete Row
                        </Button>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>

        {effectiveResultsData && effectiveResultsData.total_pages > 1 && (
          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-zinc-200/80 px-4 py-3 text-xs text-zinc-500 dark:border-zinc-800 dark:text-zinc-400">
            <span>
              Page <strong className="text-zinc-900 dark:text-zinc-100">{effectiveResultsData.page}</strong> of{' '}
              <strong className="text-zinc-900 dark:text-zinc-100">{effectiveResultsData.total_pages}</strong>{' '}
              ({effectiveResultsData.filtered_items.toLocaleString()} missing records)
            </span>
            <div className="flex items-center gap-2">
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={effectiveResultsData.page <= 1}
                onClick={() => setPage(effectiveResultsData.page - 1)}
                icon={<ChevronLeft className="h-3.5 w-3.5" />}
              >
                Previous
              </Button>
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={effectiveResultsData.page >= effectiveResultsData.total_pages}
                onClick={() => setPage(effectiveResultsData.page + 1)}
              >
                Next
                <ChevronRight className="ml-1 h-3.5 w-3.5" />
              </Button>
            </div>
          </div>
        )}
      </div>

      {/* Confirmation Dialog */}
      {confirmDeleteRec && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-[#171B1D]/70 p-4 backdrop-blur-xs"
          role="dialog"
          aria-modal="true"
          aria-labelledby="delete-row-title"
        >
          <div className="w-full max-w-lg rounded-2xl border border-[#D9DDE0] bg-[#FFFFFF] p-6 shadow-2xl dark:border-[#89939A]/35 dark:bg-[#262B2D]">
            <h3
              id="delete-row-title"
              className="font-display text-base font-bold text-[#171B1D] dark:text-[#F0EEE8]"
            >
              Delete Complete Record
            </h3>
            <p className="mt-2 text-sm font-medium text-zinc-900 dark:text-zinc-100">
              Are you sure you want to delete the complete record{' '}
              <span className="font-mono font-semibold text-[#60796A] dark:text-[#A8BBAE]">
                {confirmDeleteRec.original_key_display || '(Blank)'}
              </span>
              ?
            </p>
            <div className="mt-3 rounded-xl border border-[#D9DDE0] bg-[#FAF9F5] p-3 text-xs dark:border-[#89939A]/35 dark:bg-[#171B1D]/82">
              <p className="mb-1.5 font-semibold text-[#303638] dark:text-[#D9DDE0]">
                File A Row No.:{' '}
                <span className="font-mono text-[#60796A] dark:text-[#A8BBAE]">
                  {confirmDeleteRec.file_a_row ?? '—'}
                </span>
              </p>
              <div className="flex flex-wrap gap-x-3 gap-y-1 text-[11px] text-zinc-600 dark:text-zinc-400">
                {Object.entries(confirmDeleteRec.file_a_original || {}).map(
                  ([col, val]) => (
                    <span key={col}>
                      <strong className="text-zinc-800 dark:text-zinc-200">{col}:</strong>{' '}
                      <span className="font-mono">{val || '—'}</span>
                    </span>
                  )
                )}
              </div>
            </div>
            <p className="mt-3 text-xs leading-relaxed text-zinc-500 dark:text-zinc-400">
              All column values above will be removed together from the Missing Records table, Excel, PDF, and Print reports. Original uploaded Excel files are never modified, SL No. will recalculate automatically, and you can undo right after deleting.
            </p>
            <div className="mt-5 flex justify-end gap-2">
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => setConfirmDeleteRec(null)}
              >
                Cancel
              </Button>
              <Button
                type="button"
                size="sm"
                disabled={mutatingRowId === confirmDeleteRec.result_id}
                onClick={() => void handleConfirmDelete()}
                icon={<Trash2 className="h-3.5 w-3.5" />}
              >
                Confirm Delete
              </Button>
            </div>
          </div>
        </div>
      )}

      {/* Column Deletion Confirmation Dialog */}
      {confirmDeleteCol && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-[#171B1D]/70 p-4 backdrop-blur-xs"
          role="dialog"
          aria-modal="true"
          aria-labelledby="delete-col-title"
        >
          <div className="w-full max-w-md rounded-2xl border border-[#D9DDE0] bg-[#FFFFFF] p-6 shadow-2xl dark:border-[#89939A]/35 dark:bg-[#262B2D]">
            <h3
              id="delete-col-title"
              className="font-display text-base font-bold text-[#171B1D] dark:text-[#F0EEE8]"
            >
              Delete Column
            </h3>
            <p className="mt-2 text-sm font-medium text-zinc-900 dark:text-zinc-100">
              Are you sure you want to delete the complete column{' '}
              <span className="font-mono font-semibold text-[#60796A] dark:text-[#A8BBAE]">
                {confirmDeleteCol}
              </span>
              ?
            </p>
            <p className="mt-2.5 text-xs leading-relaxed text-zinc-500 dark:text-zinc-400">
              This removes the column header and all its values from the Missing Records table, Excel workbook, PDF report, and browser Print output. Your original File A and File B Excel workbooks will never be modified, and you can undo right after deleting.
            </p>
            <div className="mt-5 flex justify-end gap-2">
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => setConfirmDeleteCol(null)}
              >
                Cancel
              </Button>
              <Button
                type="button"
                size="sm"
                disabled={mutatingCol === confirmDeleteCol}
                onClick={() => void handleConfirmDeleteColumn()}
                icon={<Trash2 className="h-3.5 w-3.5" />}
              >
                Confirm Delete Column
              </Button>
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
