import { useEffect, useState } from 'react';
import { useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { ArrowLeft, Loader2, Printer } from 'lucide-react';
import { BrandMark } from '../assets/brandLogo';
import { Button } from '../components/ui/Button';
import { getPrintReportData } from '../services/workspaceService';
import type {
  ClassificationFilter,
  PrintReportDataResponse,
} from '../types/api';
import { formatUtcTimestamp } from '../utils/formatters';

export function PrintReportPage() {
  const { workspaceId = '', comparisonId = '' } = useParams();
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();

  const scope =
    (searchParams.get('classification')?.toUpperCase() as ClassificationFilter) ||
    'ALL';

  const [report, setReport] = useState<PrintReportDataResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!workspaceId || !comparisonId) return;
    let cancelled = false;
    setLoading(true);
    setError(null);

    getPrintReportData(workspaceId, comparisonId, scope)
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
  }, [workspaceId, comparisonId, scope]);

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-white text-zinc-900">
        <div className="inline-flex items-center gap-2 text-sm font-medium">
          <Loader2 className="h-4 w-4 animate-spin text-red-600" />
          Preparing print-ready audit report...
        </div>
      </div>
    );
  }

  if (error || !report) {
    return (
      <div className="mx-auto max-w-2xl p-8 text-sm">
        <p className="font-semibold text-red-600">{error || 'Report unavailable.'}</p>
        <Button
          variant="outline"
          className="mt-4 no-print"
          onClick={() => navigate(`/workspaces/${workspaceId}/comparisons/${comparisonId}`)}
          icon={<ArrowLeft className="h-4 w-4" />}
        >
          Back to Comparison Results
        </Button>
      </div>
    );
  }

  const changedRecords = report.records.filter(
    (r) => r.classification === 'CHANGED'
  );
  const otherRecords = report.records.filter(
    (r) => r.classification !== 'CHANGED'
  );

  return (
    <div className="min-h-screen bg-zinc-100 text-zinc-950 print:bg-white">
      {/* Screen-only Action Bar */}
      <div className="no-print sticky top-0 z-30 border-b border-zinc-200 bg-white/95 px-6 py-3 backdrop-blur-sm">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() =>
                navigate(`/workspaces/${workspaceId}/comparisons/${comparisonId}`)
              }
              icon={<ArrowLeft className="h-3.5 w-3.5" />}
            >
              Back to Results
            </Button>
            <span className="text-xs text-zinc-500">
              A4 Landscape Print Layout · Scope: <strong>{report.classification_filter}</strong>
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

      {/* Printable Report Sheet */}
      <div className="print-container mx-auto my-6 max-w-6xl space-y-6 rounded-2xl border border-zinc-200 bg-white p-8 shadow-sm print:my-0 print:rounded-none print:border-0 print:p-0 print:shadow-none">
        {/* Report Header */}
        <div className="flex flex-wrap items-start justify-between gap-4 border-b-2 border-zinc-900 pb-4">
          <div className="flex items-center gap-3">
            <BrandMark className="h-9 w-9" />
            <div>
              <h1 className="font-display text-xl font-bold tracking-tight text-zinc-950">
                EXCELCOMPARE — Audit Comparison Report
              </h1>
              <p className="text-xs text-zinc-600">
                {report.baseline_filename || 'File A'} vs{' '}
                {report.target_filename || 'File B'}
              </p>
            </div>
          </div>

          <div className="text-right font-mono text-[11px] text-zinc-600">
            <p>Comparison ID: {report.comparison_id}</p>
            <p>Executed: {formatUtcTimestamp(report.comparison_created_at)}</p>
            <p>Printed: {formatUtcTimestamp(report.generated_at)}</p>
            <p>Algorithm: v{report.algorithm_version} · Filter: {report.classification_filter}</p>
          </div>
        </div>

        {/* Executive Summary */}
        <section className="print-card rounded-xl border border-zinc-200 p-4">
          <h2 className="mb-3 font-display text-sm font-bold uppercase tracking-wider text-red-700">
            1. Executive Summary Counts
          </h2>
          <div className="grid grid-cols-2 gap-3 text-xs sm:grid-cols-5">
            <div>
              <span className="text-zinc-500">File A / File B Rows</span>
              <p className="font-mono text-base font-bold">
                {report.summary.total_file_a_records} / {report.summary.total_file_b_records}
              </p>
            </div>
            <div>
              <span className="text-zinc-500">Matched</span>
              <p className="font-mono text-base font-bold text-emerald-700">
                {report.summary.matched_records}
              </p>
            </div>
            <div>
              <span className="text-zinc-500">Changed</span>
              <p className="font-mono text-base font-bold text-amber-700">
                {report.summary.changed_records}
              </p>
            </div>
            <div>
              <span className="text-zinc-500">Missing / New</span>
              <p className="font-mono text-base font-bold text-red-700">
                {report.summary.missing_records} / {report.summary.new_records}
              </p>
            </div>
            <div>
              <span className="text-zinc-500">Dup Groups / Invalid</span>
              <p className="font-mono text-base font-bold">
                {report.summary.duplicate_groups} /{' '}
                {report.summary.invalid_file_a_records + report.summary.invalid_file_b_records}
              </p>
            </div>
          </div>
        </section>

        {/* Configuration Snapshot */}
        <section className="print-card rounded-xl border border-zinc-200 p-4 text-xs">
          <h2 className="mb-2 font-display text-sm font-bold uppercase tracking-wider text-red-700">
            2. Configuration Snapshot &amp; Audit Provenance
          </h2>
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
            <p>
              <strong>Enabled Comparison Fields:</strong>{' '}
              <span className="font-mono">
                {report.enabled_comparison_fields.join(', ') || 'None'}
              </span>
            </p>
            <p>
              <strong>Disabled Fields (Audit Only):</strong>{' '}
              <span className="font-mono">
                {report.disabled_comparison_fields.join(', ') || 'None'}
              </span>
            </p>
            <p className="sm:col-span-2 text-zinc-600">
              <strong>Normalization Rules:</strong>{' '}
              {report.diagnostics.normalization_rules_applied.join(', ')}
            </p>
          </div>
        </section>

        {/* Changed Records Side-by-Side */}
        {changedRecords.length > 0 && (
          <section>
            <h2 className="mb-2 font-display text-sm font-bold uppercase tracking-wider text-red-700">
              3. Changed Records ({changedRecords.length})
            </h2>
            <table className="w-full border-collapse text-left text-[11px]">
              <thead>
                <tr className="bg-zinc-900 text-white">
                  <th className="border border-zinc-300 px-2.5 py-2">Key</th>
                  <th className="border border-zinc-300 px-2.5 py-2">Rows (A/B)</th>
                  <th className="border border-zinc-300 px-2.5 py-2">Field</th>
                  <th className="border border-zinc-300 px-2.5 py-2">Previous (File A)</th>
                  <th className="border border-zinc-300 px-2.5 py-2">Current (File B)</th>
                </tr>
              </thead>
              <tbody>
                {changedRecords.flatMap((rec) =>
                  rec.field_differences.map((diff, idx) => (
                    <tr key={`${rec.result_id}-${idx}`}>
                      <td className="border border-zinc-300 px-2.5 py-1.5 font-mono font-semibold">
                        {rec.original_key_display}
                      </td>
                      <td className="border border-zinc-300 px-2.5 py-1.5 font-mono">
                        {rec.file_a_row || '-'} / {rec.file_b_row || '-'}
                      </td>
                      <td className="border border-zinc-300 px-2.5 py-1.5 font-semibold">
                        {diff.field_name}
                      </td>
                      <td className="border border-zinc-300 bg-red-50/70 px-2.5 py-1.5 font-mono">
                        {diff.previous_value || '<empty>'}
                      </td>
                      <td className="border border-zinc-300 bg-emerald-50/70 px-2.5 py-1.5 font-mono">
                        {diff.current_value || '<empty>'}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </section>
        )}

        {/* Missing / New / Matched / Invalid Table */}
        {otherRecords.length > 0 && (
          <section className={changedRecords.length > 0 ? 'print-page-break' : ''}>
            <h2 className="mb-2 font-display text-sm font-bold uppercase tracking-wider text-red-700">
              {changedRecords.length > 0 ? '4.' : '3.'} Audit Records ({otherRecords.length})
            </h2>
            <table className="w-full border-collapse text-left text-[11px]">
              <thead>
                <tr className="bg-zinc-900 text-white">
                  <th className="border border-zinc-300 px-2.5 py-2">Status</th>
                  <th className="border border-zinc-300 px-2.5 py-2">Key</th>
                  <th className="border border-zinc-300 px-2.5 py-2">File A Row</th>
                  <th className="border border-zinc-300 px-2.5 py-2">File B Row</th>
                  <th className="border border-zinc-300 px-2.5 py-2">Duplicate</th>
                  <th className="border border-zinc-300 px-2.5 py-2">Audit Reason</th>
                </tr>
              </thead>
              <tbody>
                {otherRecords.map((rec) => (
                  <tr key={rec.result_id}>
                    <td className="border border-zinc-300 px-2.5 py-1.5 font-semibold">
                      {rec.classification}
                    </td>
                    <td className="border border-zinc-300 px-2.5 py-1.5 font-mono">
                      {rec.original_key_display || '<blank>'}
                    </td>
                    <td className="border border-zinc-300 px-2.5 py-1.5 font-mono">
                      {rec.file_a_row ?? '—'}
                    </td>
                    <td className="border border-zinc-300 px-2.5 py-1.5 font-mono">
                      {rec.file_b_row ?? '—'}
                    </td>
                    <td className="border border-zinc-300 px-2.5 py-1.5">
                      {rec.duplicate_flags.is_duplicate ? 'Yes' : 'No'}
                    </td>
                    <td className="border border-zinc-300 px-2.5 py-1.5">
                      {rec.reason}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>
        )}

        {report.truncated && (
          <p className="text-[11px] italic text-zinc-500">
            Showing first {report.records.length.toLocaleString()} of{' '}
            {report.total_matching_records.toLocaleString()} matching records for browser printing. Download the Excel (.xlsx) report for the complete dataset.
          </p>
        )}
      </div>
    </div>
  );
}
