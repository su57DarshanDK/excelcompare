import { useCallback, useEffect, useRef, useState } from 'react';
import { AlertCircle, GitCompareArrows, Loader2, RotateCcw } from 'lucide-react';
import { MissingRecordsView } from '../components/MissingRecordsView';
import { Button } from '../components/ui/Button';
import { Card, CardContent } from '../components/ui/Card';
import {
  WorkbookDropzone,
  type WorkbookUploadSlotState,
} from '../components/WorkbookDropzone';
import type { BackendHealthState } from '../hooks/useBackendHealth';
import {
  autoCompareWorkbooks,
  createWorkspace,
  deleteWorkbookFromWorkspace,
  getComparisonSummary,
  getWorkspaceWorkbooks,
  uploadWorkbookToWorkspace,
} from '../services/workspaceService';
import type {
  AutoCompareCandidate,
  ComparisonSummary,
  ComparisonSummaryResponse,
  WorkbookSlot,
} from '../types/api';

interface CompareWorkspacePageProps {
  healthState: BackendHealthState;
}

const EMPTY_SLOT_STATE: WorkbookUploadSlotState = {
  status: 'idle',
  progress: 0,
  filename: null,
  sizeBytes: null,
  summary: null,
  errorMessage: null,
};

const ACTIVE_SESSION_KEY = 'excelcompare.active_session.v2';

export function CompareWorkspacePage({ healthState }: CompareWorkspacePageProps) {
  const [workspaceId, setWorkspaceId] = useState<string | null>(null);
  const workspacePromiseRef = useRef<Promise<string> | null>(null);

  const [slotA, setSlotA] = useState<WorkbookUploadSlotState>(EMPTY_SLOT_STATE);
  const [slotB, setSlotB] = useState<WorkbookUploadSlotState>(EMPTY_SLOT_STATE);
  const [sheetA, setSheetA] = useState<string | undefined>(undefined);
  const [sheetB, setSheetB] = useState<string | undefined>(undefined);

  const [comparing, setComparing] = useState(false);
  const [compareError, setCompareError] = useState<string | null>(null);

  const [needsIdPrompt, setNeedsIdPrompt] = useState<string | null>(null);
  const [candidates, setCandidates] = useState<AutoCompareCandidate[]>([]);
  const [selectedIdColumn, setSelectedIdColumn] = useState<string>('');

  const [comparison, setComparison] = useState<ComparisonSummaryResponse | null>(null);
  const [matchedColumn, setMatchedColumn] = useState<string>('');

  const maxSizeMb = healthState.health?.upload_policy.max_upload_size_mb ?? 25;

  useEffect(() => {
    const raw = sessionStorage.getItem(ACTIVE_SESSION_KEY);
    if (!raw) return;
    try {
      const saved = JSON.parse(raw) as {
        workspaceId?: string;
        comparisonId?: string;
        identifierColumn?: string;
      };
      if (!saved.workspaceId) return;

      void (async () => {
        try {
          const wbRes = await getWorkspaceWorkbooks(saved.workspaceId!);
          setWorkspaceId(saved.workspaceId!);
          if (wbRes.workbooks.file_a) {
            setSlotA({
              status: 'ready',
              progress: 100,
              filename: wbRes.workbooks.file_a.original_filename,
              sizeBytes: wbRes.workbooks.file_a.size_bytes,
              summary: wbRes.workbooks.file_a,
              errorMessage: null,
            });
            setSheetA(wbRes.workbooks.file_a.selected_sheet ?? undefined);
          }
          if (wbRes.workbooks.file_b) {
            setSlotB({
              status: 'ready',
              progress: 100,
              filename: wbRes.workbooks.file_b.original_filename,
              sizeBytes: wbRes.workbooks.file_b.size_bytes,
              summary: wbRes.workbooks.file_b,
              errorMessage: null,
            });
            setSheetB(wbRes.workbooks.file_b.selected_sheet ?? undefined);
          }
          if (saved.comparisonId) {
            const cmp = await getComparisonSummary(
              saved.workspaceId!,
              saved.comparisonId
            );
            setComparison(cmp);
            setMatchedColumn(
              saved.identifierColumn ||
                (Array.isArray(cmp.configuration?.identifier_columns)
                  ? String(cmp.configuration.identifier_columns[0] || '')
                  : '')
            );
          }
        } catch {
          sessionStorage.removeItem(ACTIVE_SESSION_KEY);
        }
      })();
    } catch {
      sessionStorage.removeItem(ACTIVE_SESSION_KEY);
    }
  }, []);

  const ensureWorkspace = useCallback(async (): Promise<string> => {
    if (workspaceId) return workspaceId;
    if (!workspacePromiseRef.current) {
      workspacePromiseRef.current = createWorkspace()
        .then((created) => {
          setWorkspaceId(created.workspace_id);
          return created.workspace_id;
        })
        .catch((err) => {
          workspacePromiseRef.current = null;
          throw err;
        });
    }
    return workspacePromiseRef.current;
  }, [workspaceId]);

  const clearComparisonState = () => {
    setComparison(null);
    setMatchedColumn('');
    setCompareError(null);
    setNeedsIdPrompt(null);
    setCandidates([]);
    setSelectedIdColumn('');
  };

  const handleUpload = async (slot: WorkbookSlot, file: File) => {
    const setSlot = slot === 'file_a' ? setSlotA : setSlotB;
    const setSheet = slot === 'file_a' ? setSheetA : setSheetB;
    clearComparisonState();

    setSlot({
      status: 'uploading',
      progress: 8,
      filename: file.name,
      sizeBytes: file.size,
      summary: null,
      errorMessage: null,
    });

    try {
      const wsId = await ensureWorkspace();
      const summary = await uploadWorkbookToWorkspace(wsId, slot, file, (pct) => {
        setSlot((prev) => ({ ...prev, progress: pct }));
      });
      setSlot({
        status: 'ready',
        progress: 100,
        filename: summary.original_filename,
        sizeBytes: summary.size_bytes,
        summary,
        errorMessage: null,
      });
      setSheet(summary.selected_sheet ?? summary.sheets[0]?.name);
      sessionStorage.setItem(
        ACTIVE_SESSION_KEY,
        JSON.stringify({ workspaceId: wsId })
      );
    } catch (err) {
      setSlot({
        status: 'error',
        progress: 0,
        filename: file.name,
        sizeBytes: file.size,
        summary: null,
        errorMessage:
          err instanceof Error ? err.message : 'Unable to upload Excel file.',
      });
    }
  };

  const handleRemove = async (slot: WorkbookSlot) => {
    const current = slot === 'file_a' ? slotA : slotB;
    const setSlot = slot === 'file_a' ? setSlotA : setSlotB;
    const setSheet = slot === 'file_a' ? setSheetA : setSheetB;
    clearComparisonState();

    if (workspaceId && current.summary?.workbook_id) {
      try {
        await deleteWorkbookFromWorkspace(workspaceId, current.summary.workbook_id);
      } catch {
        // Ignore if workspace already expired
      }
    }
    setSlot(EMPTY_SLOT_STATE);
    setSheet(undefined);
  };

  const handleCompare = async (explicitColumn?: string) => {
    if (!workspaceId || slotA.status !== 'ready' || slotB.status !== 'ready') return;
    setComparing(true);
    setCompareError(null);

    try {
      const res = await autoCompareWorkbooks(workspaceId, {
        file_a_sheet: sheetA ?? null,
        file_b_sheet: sheetB ?? null,
        identifier_column: explicitColumn ?? (selectedIdColumn || null),
      });

      if (res.status === 'needs_identifier_selection') {
        setNeedsIdPrompt(res.message);
        setCandidates(res.candidates);
        if (!selectedIdColumn && res.candidates.length > 0) {
          setSelectedIdColumn(res.candidates[0].column_name);
        }
        return;
      }

      if (res.comparison) {
        const idCol = res.identifier_column || selectedIdColumn || '';
        setNeedsIdPrompt(null);
        setCandidates([]);
        setComparison(res.comparison);
        setMatchedColumn(idCol);
        sessionStorage.setItem(
          ACTIVE_SESSION_KEY,
          JSON.stringify({
            workspaceId,
            comparisonId: res.comparison.comparison_id,
            identifierColumn: idCol,
          })
        );
      }
    } catch (err) {
      setCompareError(
        err instanceof Error ? err.message : 'Failed to compare Excel workbooks.'
      );
    } finally {
      setComparing(false);
    }
  };

  const handleReset = () => {
    sessionStorage.removeItem(ACTIVE_SESSION_KEY);
    workspacePromiseRef.current = null;
    setWorkspaceId(null);
    setSlotA(EMPTY_SLOT_STATE);
    setSlotB(EMPTY_SLOT_STATE);
    setSheetA(undefined);
    setSheetB(undefined);
    clearComparisonState();
  };

  const handleSummaryChange = (nextSummary: ComparisonSummary) => {
    setComparison((prev) => (prev ? { ...prev, summary: nextSummary } : null));
  };

  const bothReady = slotA.status === 'ready' && slotB.status === 'ready';

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
        <div>
          <h1 className="font-display text-2xl font-extrabold tracking-tight text-zinc-950 sm:text-3xl dark:text-white">
            Find Records{' '}
            <span className="bg-gradient-to-r from-red-600 via-rose-500 to-red-500 bg-clip-text text-transparent">
              Missing From File B
            </span>
          </h1>
          <p className="mt-1 text-xs text-zinc-600 sm:text-sm dark:text-zinc-400">
            One-way comparison: File A is checked against File B, listing only records present in File A that are absent in File B.
          </p>
        </div>

        {comparison && (
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={handleReset}
            icon={<RotateCcw className="h-3.5 w-3.5" />}
          >
            New Comparison
          </Button>
        )}
      </div>

      {/* Upload Areas */}
      <Card>
        <CardContent className="space-y-5 py-6">
          <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
            <WorkbookDropzone
              slotLabel="FILE A – MAIN / MASTER FILE"
              periodTitle="The original/reference Excel workbook"
              exampleHint="Master (.xlsx or .xls)"
              maxSizeMb={maxSizeMb}
              slotState={slotA}
              selectedSheet={sheetA}
              onSheetChange={(next) => {
                setSheetA(next);
                clearComparisonState();
              }}
              onUploadFile={(file) => void handleUpload('file_a', file)}
              onRemoveFile={() => void handleRemove('file_a')}
            />

            <WorkbookDropzone
              slotLabel="FILE B – SECONDARY FILE"
              periodTitle="The workbook to compare against File A"
              exampleHint="Secondary (.xlsx or .xls)"
              maxSizeMb={maxSizeMb}
              slotState={slotB}
              selectedSheet={sheetB}
              onSheetChange={(next) => {
                setSheetB(next);
                clearComparisonState();
              }}
              onUploadFile={(file) => void handleUpload('file_b', file)}
              onRemoveFile={() => void handleRemove('file_b')}
            />
          </div>

          {needsIdPrompt && (
            <div className="flex flex-col gap-3 rounded-xl border border-amber-300 bg-amber-50/80 p-4 text-xs sm:flex-row sm:items-center sm:justify-between dark:border-amber-500/35 dark:bg-amber-500/10">
              <div className="space-y-1">
                <p className="font-semibold text-amber-950 dark:text-amber-200">
                  Select Matching Column
                </p>
                <p className="text-amber-800 dark:text-amber-300">
                  {needsIdPrompt}
                </p>
              </div>

              {candidates.length > 0 && (
                <div className="shrink-0">
                  <label htmlFor="matching-column-select" className="sr-only">
                    Select matching column
                  </label>
                  <select
                    id="matching-column-select"
                    value={selectedIdColumn}
                    onChange={(e) => setSelectedIdColumn(e.target.value)}
                    className="h-9 rounded-xl border border-amber-300 bg-white px-3 text-xs font-medium text-zinc-900 focus:border-red-500 focus:outline-none dark:border-amber-500/40 dark:bg-zinc-900 dark:text-zinc-100"
                  >
                    {candidates.map((c) => (
                      <option key={c.column_name} value={c.column_name}>
                        {c.column_name}
                        {c.target_column !== c.column_name
                          ? ` ↔ ${c.target_column}`
                          : ''}
                      </option>
                    ))}
                  </select>
                </div>
              )}
            </div>
          )}

          {compareError && (
            <div className="flex items-center gap-2 rounded-xl border border-red-300 bg-red-50/80 px-4 py-3 text-xs font-medium text-red-700 dark:border-red-500/30 dark:bg-red-500/10 dark:text-red-300">
              <AlertCircle className="h-4 w-4 shrink-0" />
              <span>{compareError}</span>
            </div>
          )}

          <div className="flex flex-col items-center justify-between gap-3 border-t border-zinc-100 pt-4 sm:flex-row dark:border-zinc-800/80">
            <p className="text-xs text-zinc-500 dark:text-zinc-400">
              {bothReady
                ? 'Both workbooks ready. Click COMPARE to list File A records missing from File B.'
                : 'Upload File A (Master) and File B (Secondary) to compare.'}
            </p>

            <Button
              type="button"
              size="lg"
              disabled={!bothReady || comparing}
              onClick={() =>
                void handleCompare(needsIdPrompt ? selectedIdColumn : undefined)
              }
              icon={
                comparing ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <GitCompareArrows className="h-4 w-4" />
                )
              }
            >
              {comparing ? 'COMPARING...' : 'COMPARE'}
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* Missing Records Output */}
      {comparison && workspaceId && (
        <MissingRecordsView
          workspaceId={workspaceId}
          comparison={comparison}
          identifierColumn={matchedColumn}
          file1Name={
            comparison.baseline_filename || slotA.filename || 'File A (Master)'
          }
          file2Name={
            comparison.target_filename || slotB.filename || 'File B (Secondary)'
          }
          onSummaryChange={handleSummaryChange}
        />
      )}
    </div>
  );
}
