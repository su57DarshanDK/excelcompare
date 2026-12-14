import { useEffect, useMemo, useState } from 'react';
import { useLocation, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { ArrowLeft, Loader2, Printer } from 'lucide-react';
import { BrandMark } from '../assets/brandLogo';
import { Button } from '../components/ui/Button';
import { getPrintReportData } from '../services/workspaceService';
import type { PrintReportDataResponse } from '../types/api';
import { formatUtcTimestamp } from '../utils/formatters';

export const PRINT_REPORT_FALLBACK_KEY = 'excelcompare.print_report.v1';

function loadSessionPrintFallback(comparisonId: string): PrintReportDataResponse | null {
  try {
    const raw = sessionStorage.getItem(PRINT_REPORT_FALLBACK_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as PrintReportDataResponse;
    return parsed?.comparison_id === comparisonId ? parsed : null;
  } catch {
    return null;
  }
}

export function PrintReportPage() {
  const { workspaceId = '', comparisonId = '' } = useParams();
  const [searchParams] = useSearchParams();
  const location = useLocation();
  const navigate = useNavigate();

  const search = searchParams.get('search') || '';
  const sortBy = searchParams.get('sortBy') || undefined;
  const sortDir = (searchParams.get('sortDir') as 'asc' | 'desc') || 'asc';

  const navStateReport =
    (location.state as { printReport?: PrintReportDataResponse } | null)?.printReport ??
    null;

  const [report, setReport] = useState<PrintReportDataResponse | null>(
    () => navStateReport || loadSessionPrintFallback(comparisonId)
  );
  const [loading, setLoading] = useState(() => !navStateReport && !loadSessionPrintFallback(comparisonId));
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (navStateReport && navStateReport.comparison_id === comparisonId) {
      setReport(navStateReport);
      setLoading(false);
      setError(null);
      return;
    }
    const fallback = loadSessionPrintFallback(comparisonId);
    if (fallback) {
      setReport(fallback);
      setLoading(false);
      setError(null);
      return;
    }
    if (!workspaceId || !comparisonId || workspaceId === 'stateless') {
      setLoading(false);
      setError('Print report data is no longer in browser memory. Please re-run the comparison.');
      return;
    }
    let cancelled = false;
    setLoading(true);
    setError(null);

    getPrintReportData(workspaceId, comparisonId, {
      classification: 'MISSING',
      search: search || undefined,
      sortBy,
      sortDir,
    })
      .then((res) => {
        if (!cancelled) setReport(res);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(
            err instanceof Error ? err.message : 'Failed to load print report.'
          );
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [workspaceId, comparisonId, search, sortBy, sortDir, navStateReport]);

  const idColumn = useMemo(() => {
    const idCols = report?.configuration?.identifier_columns;
    return Array.isArray(idCols) && idCols.length > 0 ? String(idCols[0]) : '';
  }, [report]);

  const orderedCols = useMemo(() => {
    if (!report) return [];
    const deletedCols = new Set(
      Array.isArray(report.configuration?.deleted_columns)
        ? (report.configuration.deleted_columns as string[])
        : []
    );
    const raw: string[] = [];
    const seen = new Set<string>();
    for (const rec of report.records) {
      if (!rec.file_a_original) continue;
      for (const k of Object.keys(rec.file_a_original)) {
        if (!seen.has(k) && !deletedCols.has(k)) {
          seen.add(k);
          raw.push(k);
        }
      }
    }
    if (idColumn && seen.has(idColumn) && !deletedCols.has(idColumn)) {
      return [idColumn, ...raw.filter((c) => c !== idColumn)];
    }
    return raw;
  }, [report, idColumn]);

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#F0EEE8] text-[#171B1D]">
        <div className="inline-flex items-center gap-2 text-sm font-medium">
          <Loader2 className="h-4 w-4 animate-spin text-[#60796A]" />
          Preparing Missing Records print report...
        </div>
      </div>
    );
  }

  if (error || !report) {
    return (
      <div className="mx-auto max-w-2xl p-8 text-sm">
        <p className="font-semibold text-[#171B1D]">{error || 'Report unavailable.'}</p>
        <Button
          variant="outline"
          className="mt-4 no-print"
          onClick={() => navigate('/compare')}
          icon={<ArrowLeft className="h-4 w-4" />}
        >
          Back to Compare Files
        </Button>
      </div>
    );
  }

  const foundInBoth = report.summary.matched_records + report.summary.changed_records;

  return (
    <div className="min-h-screen bg-zinc-100 text-zinc-950 print:bg-white">
      <div className="no-print sticky top-0 z-30 border-b border-zinc-200 bg-white/95 px-6 py-3 backdrop-blur-sm">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => navigate('/compare')}
              icon={<ArrowLeft className="h-3.5 w-3.5" />}
            >
              Back to Compare Files
            </Button>
            <span className="text-xs text-zinc-500">
              A4 Landscape Print · Missing Records from File A ({report.records.length.toLocaleString()})
            </span>
          </div>
          <Button
            type="button"
            size="sm"
            onClick={() => window.print()}
            icon={<Printer className="h-3.5 w-3.5" />}
          >
            Print / Save as PDF
          </Button>
        </div>
      </div>

      <div className="print-container mx-auto my-6 max-w-6xl space-y-5 rounded-2xl border border-zinc-200 bg-white p-8 shadow-sm print:my-0 print:rounded-none print:border-0 print:p-0 print:shadow-none">
        <div className="flex flex-wrap items-start justify-between gap-4 border-b-2 border-zinc-900 pb-4">
          <div className="flex items-center gap-3">
            <BrandMark className="h-9 w-9" />
            <div>
              <h1 className="font-display text-xl font-bold tracking-tight text-zinc-950">
                EXCELCOMPARE — Missing Records Report
              </h1>
              <p className="text-xs text-zinc-600">
                File A (Master): {report.baseline_filename || 'File A'} · File B (Secondary):{' '}
                {report.target_filename || 'File B'}
                {idColumn ? ` · Matching column: ${idColumn}` : ''}
              </p>
            </div>
          </div>

          <div className="text-right font-mono text-[11px] text-zinc-600">
            <p>Compared: {formatUtcTimestamp(report.comparison_created_at)}</p>
            <p>Printed: {formatUtcTimestamp(report.generated_at)}</p>
          </div>
        </div>

        <section className="print-card rounded-xl border border-zinc-200 p-4">
          <div className="grid grid-cols-2 gap-3 text-xs sm:grid-cols-4">
            <div>
              <span className="text-zinc-500">Total Records in File A</span>
              <p className="font-mono text-base font-bold">
                {report.summary.total_file_a_records.toLocaleString()}
              </p>
            </div>
            <div>
              <span className="text-zinc-500">Total Records in File B</span>
              <p className="font-mono text-base font-bold">
                {report.summary.total_file_b_records.toLocaleString()}
              </p>
            </div>
            <div>
              <span className="text-[#89939A]">Found in Both Files</span>
              <p className="font-mono text-base font-bold text-[#60796A]">
                {foundInBoth.toLocaleString()}
              </p>
            </div>
            <div>
              <span className="text-[#89939A]">Missing from File B</span>
              <p className="font-mono text-base font-bold text-[#171B1D]">
                {report.records.length.toLocaleString()}
              </p>
            </div>
          </div>
        </section>

        <section>
          <h2 className="mb-2 font-display text-sm font-bold uppercase tracking-wider text-[#303638]">
            Missing Records ({report.records.length.toLocaleString()})
          </h2>
          {report.records.length === 0 ? (
            <p className="text-xs text-zinc-500">
              No missing records found. Every File A record exists in File B.
            </p>
          ) : (
            <table className="w-full border-collapse text-left text-[11px]">
              <thead>
                <tr className="bg-zinc-900 text-white">
                  <th className="border border-zinc-300 px-2.5 py-2 text-right">SL No.</th>
                  <th className="border border-zinc-300 px-2.5 py-2 text-right">File A Row No.</th>
                  {orderedCols.map((col) => (
                    <th key={col} className="border border-zinc-300 px-2.5 py-2">
                      {col}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {report.records.map((rec, idx) => {
                  const slNo = rec.sl_no ?? idx + 1;
                  const orig = rec.file_a_original || {};
                  return (
                    <tr key={rec.result_id}>
                      <td className="border border-zinc-300 px-2.5 py-1.5 text-right font-mono font-semibold">
                        {slNo}
                      </td>
                      <td className="border border-zinc-300 px-2.5 py-1.5 text-right font-mono font-semibold">
                        {rec.file_a_row ?? '—'}
                      </td>
                      {orderedCols.map((col, cIdx) => (
                        <td
                          key={`${rec.result_id}-${col}`}
                          className={
                            cIdx === 0
                              ? 'border border-zinc-300 px-2.5 py-1.5 font-mono font-semibold'
                              : 'border border-zinc-300 px-2.5 py-1.5'
                          }
                        >
                          {orig[col] !== undefined && orig[col] !== ''
                            ? orig[col]
                            : '—'}
                        </td>
                      ))}
                    </tr>
                  );
                })}
              </tbody>
            </table>
          )}
        </section>
      </div>
    </div>
  );
}
