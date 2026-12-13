import { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import {
  AlertCircle,
  ArrowLeft,
  Clock,
  Cpu,
  Download,
  FileSpreadsheet,
  FileText,
  GitCompareArrows,
  Loader2,
  Printer,
  ShieldCheck,
  SlidersHorizontal,
} from 'lucide-react';
import { ComparisonResultsTable } from '../components/comparison/ComparisonResultsTable';
import { ComparisonSummaryCards } from '../components/comparison/ComparisonSummaryCards';
import { DuplicateGroupViewer } from '../components/comparison/DuplicateGroupViewer';
import { RecordAuditDrawer } from '../components/comparison/RecordAuditDrawer';
import { Badge } from '../components/ui/Badge';
import { Button } from '../components/ui/Button';
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '../components/ui/Card';
import {
  downloadComparisonPdf,
  downloadComparisonXlsx,
  getComparisonResultDetail,
  getComparisonResults,
  getComparisonSummary,
} from '../services/workspaceService';
import type {
  ClassificationFilter,
  ComparisonRecord,
  ComparisonSummaryResponse,
  PaginatedComparisonResultsResponse,
} from '../types/api';

const EXPORT_SCOPE_OPTIONS: Array<{ value: ClassificationFilter; label: string }> = [
  { value: 'ALL', label: 'Complete Report (All Records)' },
  { value: 'MISSING', label: 'Missing Records Only' },
  { value: 'NEW', label: 'New Records Only' },
  { value: 'CHANGED', label: 'Changed Records Only' },
  { value: 'DUPLICATE', label: 'Duplicate Records Only' },
];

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

export function ComparisonResultsPage() {
  const { workspaceId = '', comparisonId = '' } = useParams();
  const navigate = useNavigate();

  const [summaryData, setSummaryData] =
    useState<ComparisonSummaryResponse | null>(null);
  const [summaryError, setSummaryError] = useState<string | null>(null);
  const [summaryLoading, setSummaryLoading] = useState(true);

  const [resultsData, setResultsData] =
    useState<PaginatedComparisonResultsResponse | null>(null);
  const [resultsLoading, setResultsLoading] = useState(false);
  const [resultsError, setResultsError] = useState<string | null>(null);

  const [classification, setClassification] =
    useState<ClassificationFilter>('ALL');
  const [duplicateOnly, setDuplicateOnly] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [page, setPage] = useState(1);

  const [exportScope, setExportScope] = useState<ClassificationFilter>('ALL');
  const [exportingKind, setExportingKind] = useState<'xlsx' | 'pdf' | null>(null);
  const [exportError, setExportError] = useState<string | null>(null);

  const [selectedRecord, setSelectedRecord] =
    useState<ComparisonRecord | null>(null);

  useEffect(() => {
    if (!workspaceId || !comparisonId) return;
    let cancelled = false;
    setSummaryLoading(true);
    setSummaryError(null);

    getComparisonSummary(workspaceId, comparisonId)
      .then((res) => {
        if (!cancelled) setSummaryData(res);
      })
      .catch((err) => {
        if (!cancelled) {
          setSummaryError(
            err instanceof Error
              ? err.message
              : 'Failed to load comparison summary.'
          );
        }
      })
      .finally(() => {
        if (!cancelled) setSummaryLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [workspaceId, comparisonId]);

  useEffect(() => {
    if (!workspaceId || !comparisonId) return;
    let cancelled = false;
    setResultsLoading(true);
    setResultsError(null);

    getComparisonResults(workspaceId, comparisonId, {
      classification,
      duplicateOnly,
      search: searchQuery,
      page,
      pageSize: 50,
    })
      .then((res) => {
        if (!cancelled) setResultsData(res);
      })
      .catch((err) => {
        if (!cancelled) {
          setResultsError(
            err instanceof Error
              ? err.message
              : 'Failed to load comparison results.'
          );
        }
      })
      .finally(() => {
        if (!cancelled) setResultsLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [
    workspaceId,
    comparisonId,
    classification,
    duplicateOnly,
    searchQuery,
    page,
  ]);

  const handleOpenAudit = async (record: ComparisonRecord) => {
    setSelectedRecord(record);
    try {
      const full = await getComparisonResultDetail(
        workspaceId,
        comparisonId,
        record.result_id
      );
      setSelectedRecord(full);
    } catch {
      // Keep summary record already rendered if detail refresh fails
    }
  };

  const handleExport = async (kind: 'xlsx' | 'pdf') => {
    setExportingKind(kind);
    setExportError(null);
    try {
      const { blob, filename } =
        kind === 'xlsx'
          ? await downloadComparisonXlsx(workspaceId, comparisonId, exportScope)
          : await downloadComparisonPdf(workspaceId, comparisonId, exportScope);
      triggerBrowserDownload(blob, filename);
    } catch (err) {
      setExportError(
        err instanceof Error ? err.message : `Failed to export ${kind.toUpperCase()} report.`
      );
    } finally {
      setExportingKind(null);
    }
  };

  if (summaryLoading) {
    return (
      <div className="flex min-h-[320px] items-center justify-center">
        <div className="inline-flex items-center gap-2.5 rounded-full border border-zinc-200 bg-white px-5 py-2.5 text-sm font-medium text-zinc-700 shadow-xs dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-200">
          <Loader2 className="h-4 w-4 animate-spin text-red-500" />
          Loading comparison audit results...
        </div>
      </div>
    );
  }

  if (summaryError || !summaryData) {
    return (
      <Card>
        <CardHeader>
          <div>
            <CardTitle>Unable to Load Comparison Results</CardTitle>
            <CardDescription>{summaryError || 'Comparison not found.'}</CardDescription>
          </div>
        </CardHeader>
        <CardContent>
          <Button
            variant="outline"
            onClick={() => navigate('/compare/new')}
            icon={<ArrowLeft className="h-4 w-4" />}
          >
            Return to New Comparison
          </Button>
        </CardContent>
      </Card>
    );
  }

  const enabledFields = Array.isArray(summaryData.configuration?.compared_fields)
    ? (summaryData.configuration.compared_fields as string[])
    : [];
  const disabledFields = summaryData.disabled_comparison_fields ?? [];
  const idCols = Array.isArray(summaryData.configuration?.identifier_columns)
    ? (summaryData.configuration.identifier_columns as string[])
    : [];

  return (
    <div className="space-y-6 animate-fade-up">
      {/* Header & Report Export Toolbar */}
      <Card>
        <CardContent className="space-y-4 py-5">
          <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-center">
            <div className="space-y-1.5">
              <div className="flex flex-wrap items-center gap-2">
                <Badge tone="crimson">
                  <GitCompareArrows className="h-3 w-3" />
                  Comparison Complete
                </Badge>
                <Badge tone="neutral">
                  <Cpu className="h-3 w-3" />
                  Engine v{summaryData.algorithm_version}
                </Badge>
                <Badge tone="neutral">
                  <Clock className="h-3 w-3" />
                  {summaryData.diagnostics.execution_time_ms.toFixed(1)} ms (
                  {summaryData.diagnostics.records_per_second.toLocaleString()} rec/s)
                </Badge>
              </div>
              <h2 className="font-display text-xl font-bold tracking-tight text-zinc-950 dark:text-white">
                Reconciliation Audit Results
              </h2>
              <p className="font-mono text-xs text-zinc-500 dark:text-zinc-400">
                {summaryData.baseline_filename || 'File A'} vs{' '}
                {summaryData.target_filename || 'File B'} · ID:{' '}
                {summaryData.comparison_id}
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-2.5">
              <Button
                variant="outline"
                size="sm"
                onClick={() => navigate('/compare/new')}
                icon={<ArrowLeft className="h-3.5 w-3.5" />}
              >
                New Comparison
              </Button>
            </div>
          </div>

          {/* Reporting Controls */}
          <div className="flex flex-col gap-3 rounded-xl border border-zinc-200/80 bg-zinc-50/80 p-3.5 sm:flex-row sm:items-center sm:justify-between dark:border-zinc-800 dark:bg-zinc-950/60">
            <div className="flex flex-wrap items-center gap-2.5">
              <label
                htmlFor="export-scope-select"
                className="text-xs font-semibold text-zinc-700 dark:text-zinc-300"
              >
                Report Scope:
              </label>
              <select
                id="export-scope-select"
                value={exportScope}
                onChange={(e) => setExportScope(e.target.value as ClassificationFilter)}
                className="h-8 rounded-lg border border-zinc-200 bg-white px-3 text-xs font-medium text-zinc-900 focus:border-red-500 focus:outline-none dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-100"
              >
                {EXPORT_SCOPE_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <Button
                type="button"
                size="sm"
                onClick={() => void handleExport('xlsx')}
                disabled={exportingKind !== null}
                icon={
                  exportingKind === 'xlsx' ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <FileSpreadsheet className="h-3.5 w-3.5" />
                  )
                }
              >
                {exportingKind === 'xlsx' ? 'Exporting Excel...' : 'Download Excel'}
              </Button>

              <Button
                type="button"
                variant="secondary"
                size="sm"
                onClick={() => void handleExport('pdf')}
                disabled={exportingKind !== null}
                icon={
                  exportingKind === 'pdf' ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <FileText className="h-3.5 w-3.5" />
                  )
                }
              >
                {exportingKind === 'pdf' ? 'Generating PDF...' : 'Download PDF'}
              </Button>

              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() =>
                  navigate(
                    `/workspaces/${workspaceId}/comparisons/${comparisonId}/print?classification=${encodeURIComponent(exportScope)}`
                  )
                }
                icon={<Printer className="h-3.5 w-3.5" />}
              >
                Print Report
              </Button>
            </div>
          </div>

          {exportError && (
            <div className="flex items-center gap-2 rounded-xl border border-red-300 bg-red-50/70 px-4 py-2.5 text-xs font-medium text-red-700 dark:border-red-500/30 dark:bg-red-500/10 dark:text-red-300">
              <AlertCircle className="h-4 w-4 shrink-0" />
              <span>{exportError}</span>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Summary KPI Cards */}
      <ComparisonSummaryCards summary={summaryData.summary} />

      {/* Configuration Snapshot & Selected/Disabled Fields */}
      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <SlidersHorizontal className="h-4 w-4 text-red-500" />
            <div>
              <CardTitle>Saved Configuration Snapshot</CardTitle>
              <CardDescription>
                Immutable configuration used for this historical comparison run.
              </CardDescription>
            </div>
          </div>
          <Badge tone="neutral">
            <Download className="h-3 w-3" />
            Reproducible Snapshot
          </Badge>
        </CardHeader>
        <CardContent className="grid grid-cols-1 gap-4 text-xs md:grid-cols-3">
          <div className="rounded-xl border border-zinc-200/80 p-3.5 dark:border-zinc-800">
            <p className="font-semibold text-zinc-900 dark:text-zinc-100">
              Identification Keys
            </p>
            <p className="mt-1.5 font-mono text-red-600 dark:text-rose-400">
              {idCols.join(' + ') || '—'}
            </p>
          </div>

          <div className="rounded-xl border border-zinc-200/80 p-3.5 dark:border-zinc-800">
            <p className="font-semibold text-zinc-900 dark:text-zinc-100">
              Enabled Comparison Fields ({enabledFields.length})
            </p>
            <div className="mt-1.5 flex flex-wrap gap-1.5">
              {enabledFields.length > 0 ? (
                enabledFields.map((f) => (
                  <Badge key={f} tone="emerald" className="font-mono text-[10px]">
                    {f}
                  </Badge>
                ))
              ) : (
                <span className="text-zinc-500">None (presence check only)</span>
              )}
            </div>
          </div>

          <div className="rounded-xl border border-zinc-200/80 p-3.5 dark:border-zinc-800">
            <p className="font-semibold text-zinc-900 dark:text-zinc-100">
              Disabled Fields (Audit Preserved) ({disabledFields.length})
            </p>
            <div className="mt-1.5 flex flex-wrap gap-1.5">
              {disabledFields.length > 0 ? (
                disabledFields.map((f) => (
                  <Badge key={f} tone="neutral" className="font-mono text-[10px]">
                    {f}
                  </Badge>
                ))
              ) : (
                <span className="text-zinc-500">All mapped fields enabled</span>
              )}
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Normalization & Warnings Provenance */}
      <Card>
        <CardContent className="flex flex-col gap-3 py-4 text-xs sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-start gap-2.5">
            <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-red-500" />
            <div>
              <p className="font-semibold text-zinc-900 dark:text-zinc-100">
                Active Normalization &amp; Matching Rules
              </p>
              <p className="mt-0.5 text-zinc-500 dark:text-zinc-400">
                {summaryData.diagnostics.pairing_strategy}
              </p>
            </div>
          </div>
          <div className="flex flex-wrap gap-1.5">
            {summaryData.diagnostics.normalization_rules_applied.map((rule) => (
              <Badge key={rule} tone="neutral" className="font-mono text-[10px]">
                {rule}
              </Badge>
            ))}
          </div>
        </CardContent>
      </Card>

      {/* Duplicate Groups Viewer */}
      <DuplicateGroupViewer
        groups={summaryData.duplicate_groups}
        onFilterByKey={(keyDisplay) => {
          setClassification('ALL');
          setDuplicateOnly(true);
          setSearchQuery(keyDisplay);
          setPage(1);
        }}
      />

      {/* Filterable & Paginated Results Table */}
      <ComparisonResultsTable
        data={resultsData}
        loading={resultsLoading}
        error={resultsError}
        classification={classification}
        duplicateOnly={duplicateOnly}
        searchQuery={searchQuery}
        onClassificationChange={(next) => {
          setClassification(next);
          setPage(1);
        }}
        onDuplicateOnlyChange={(next) => {
          setDuplicateOnly(next);
          setPage(1);
        }}
        onSearchChange={(next) => {
          setSearchQuery(next);
          setPage(1);
        }}
        onPageChange={(nextPage) => setPage(nextPage)}
        onSelectRecord={(rec) => void handleOpenAudit(rec)}
      />

      {/* Record Audit Drawer */}
      <RecordAuditDrawer
        record={selectedRecord}
        onClose={() => setSelectedRecord(null)}
      />
    </div>
  );
}
