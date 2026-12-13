import { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  AlertCircle,
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  Check,
  CheckCircle2,
  ClipboardCheck,
  FileSpreadsheet,
  GitCompareArrows,
  KeyRound,
  Layers,
  ListChecks,
  RotateCcw,
  ShieldCheck,
  SlidersHorizontal,
  Table2,
} from 'lucide-react';
import { ColumnMappingEditor } from '../components/ColumnMappingEditor';
import {
  WorkbookDropzone,
  type WorkbookUploadSlotState,
} from '../components/WorkbookDropzone';
import { WorkbookPreviewTable } from '../components/WorkbookPreviewTable';
import { Badge } from '../components/ui/Badge';
import { Button } from '../components/ui/Button';
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '../components/ui/Card';
import type { BackendHealthState } from '../hooks/useBackendHealth';
import { ApiClientError } from '../services/apiClient';
import {
  createWorkspace,
  deleteWorkbookFromWorkspace,
  executeComparison,
  getMappingSuggestions,
  getWorkbookPreview,
  saveWorkspaceConfiguration,
  uploadWorkbookToWorkspace,
} from '../services/workspaceService';
import type {
  ColumnMapping,
  ConfigurationValidationResponse,
  FieldComparisonRules,
  IdentifierMode,
  MappingSuggestion,
  WorkbookSlot,
  WorksheetPreviewResponse,
  WorksheetSummary,
} from '../types/api';
import { cn } from '../utils/cn';

interface NewComparisonPageProps {
  healthState?: BackendHealthState;
}

const STEPS = [
  { id: 1, title: 'Upload Workbooks', short: 'Upload', icon: FileSpreadsheet },
  { id: 2, title: 'Select Worksheets', short: 'Sheets', icon: Layers },
  { id: 3, title: 'Preview Data', short: 'Preview', icon: Table2 },
  { id: 4, title: 'Map Columns', short: 'Map', icon: SlidersHorizontal },
  { id: 5, title: 'Configure Identification', short: 'Identify', icon: KeyRound },
  { id: 6, title: 'Select Comparison Fields', short: 'Fields', icon: ListChecks },
  { id: 7, title: 'Review Configuration', short: 'Review', icon: ClipboardCheck },
] as const;

const EMPTY_SLOT_STATE: WorkbookUploadSlotState = {
  status: 'idle',
  progress: 0,
  filename: null,
  sizeBytes: null,
  summary: null,
  errorMessage: null,
};

export function NewComparisonPage({ healthState }: NewComparisonPageProps) {
  const navigate = useNavigate();
  const [activeStep, setActiveStep] = useState<number>(1);
  const [workspaceId, setWorkspaceId] = useState<string | null>(null);
  const [workspaceError, setWorkspaceError] = useState<string | null>(null);

  const [slotA, setSlotA] = useState<WorkbookUploadSlotState>(EMPTY_SLOT_STATE);
  const [slotB, setSlotB] = useState<WorkbookUploadSlotState>(EMPTY_SLOT_STATE);

  const [sheetA, setSheetA] = useState<string>('');
  const [sheetB, setSheetB] = useState<string>('');

  // Step 3 preview state
  const [previewTab, setPreviewTab] = useState<WorkbookSlot>('file_a');
  const [previewData, setPreviewData] = useState<WorksheetPreviewResponse | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [previewError, setPreviewError] = useState<string | null>(null);
  const [previewPage, setPreviewPage] = useState(1);
  const [previewSearch, setPreviewSearch] = useState('');

  // Step 4 column mapping state
  const [mappings, setMappings] = useState<ColumnMapping[]>([]);
  const [pendingSuggestions, setPendingSuggestions] = useState<MappingSuggestion[]>([]);
  const [loadingSuggestions, setLoadingSuggestions] = useState(false);

  // Step 5 & 6 identification & field comparison state
  const [identifierMode, setIdentifierMode] = useState<IdentifierMode>('single');
  const [identifierColumns, setIdentifierColumns] = useState<string[]>([]);
  const [comparedFields, setComparedFields] = useState<string[]>([]);
  const [requireFieldComparison, setRequireFieldComparison] = useState(true);
  const [caseSensitiveIds, setCaseSensitiveIds] = useState(false);
  const [trimWhitespace, setTrimWhitespace] = useState(true);

  // Step 7 validation & execution state
  const [fieldRules, setFieldRules] = useState<FieldComparisonRules>({
    trim_field_whitespace: true,
    case_sensitive_values: true,
    normalize_numeric_values: false,
    normalize_dates: true,
    treat_blank_and_null_equal: true,
  });
  const [savingConfig, setSavingConfig] = useState(false);
  const [executingComparison, setExecutingComparison] = useState(false);
  const [configError, setConfigError] = useState<string | null>(null);
  const [savedValidation, setSavedValidation] =
    useState<ConfigurationValidationResponse | null>(null);

  const maxSizeMb = healthState?.health?.upload_policy.max_upload_size_mb ?? 25;

  const bothUploaded =
    slotA.status === 'ready' &&
    slotA.summary !== null &&
    slotB.status === 'ready' &&
    slotB.summary !== null;

  const sheetASummary: WorksheetSummary | undefined = useMemo(
    () => slotA.summary?.sheets.find((s) => s.name === sheetA) ?? slotA.summary?.sheets[0],
    [slotA.summary, sheetA]
  );

  const sheetBSummary: WorksheetSummary | undefined = useMemo(
    () => slotB.summary?.sheets.find((s) => s.name === sheetB) ?? slotB.summary?.sheets[0],
    [slotB.summary, sheetB]
  );

  const bothSheetsValid = Boolean(
    bothUploaded &&
      sheetASummary &&
      sheetBSummary &&
      !sheetASummary.is_empty &&
      !sheetBSummary.is_empty
  );

  const mappedSourceSet = useMemo(
    () => new Set(mappings.map((m) => m.source_column)),
    [mappings]
  );

  const hasValidMappings = useMemo(() => {
    if (mappings.length === 0) return false;
    const sources = new Set<string>();
    const targets = new Set<string>();
    for (const m of mappings) {
      if (!m.source_column || !m.target_column) return false;
      if (sources.has(m.source_column) || targets.has(m.target_column)) return false;
      sources.add(m.source_column);
      targets.add(m.target_column);
    }
    return true;
  }, [mappings]);

  const hasValidIdentifiers = useMemo(() => {
    if (!hasValidMappings) return false;
    const validIds = identifierColumns.filter((c) => mappedSourceSet.has(c));
    if (identifierMode === 'single') return validIds.length === 1;
    return validIds.length >= 2;
  }, [hasValidMappings, identifierColumns, identifierMode, mappedSourceSet]);

  const maxReachableStep = useMemo(() => {
    if (!bothUploaded) return 1;
    if (!bothSheetsValid) return 3;
    if (!hasValidMappings) return 4;
    if (!hasValidIdentifiers) return 5;
    return 7;
  }, [bothUploaded, bothSheetsValid, hasValidMappings, hasValidIdentifiers]);

  const resetDownstreamConfig = useCallback(() => {
    setMappings([]);
    setPendingSuggestions([]);
    setIdentifierColumns([]);
    setComparedFields([]);
    setSavedValidation(null);
    setConfigError(null);
  }, []);

  const handleResetWorkspace = useCallback(() => {
    setWorkspaceId(null);
    setWorkspaceError(null);
    setSlotA(EMPTY_SLOT_STATE);
    setSlotB(EMPTY_SLOT_STATE);
    setSheetA('');
    setSheetB('');
    setPreviewData(null);
    setPreviewError(null);
    setPreviewPage(1);
    setPreviewSearch('');
    resetDownstreamConfig();
    setActiveStep(1);
  }, [resetDownstreamConfig]);

  const ensureWorkspace = useCallback(async (): Promise<string> => {
    if (workspaceId) return workspaceId;
    const created = await createWorkspace();
    setWorkspaceId(created.workspace_id);
    return created.workspace_id;
  }, [workspaceId]);

  const handleUploadSlot = useCallback(
    async (slot: WorkbookSlot, file: File) => {
      const setSlot = slot === 'file_a' ? setSlotA : setSlotB;
      setWorkspaceError(null);
      setSavedValidation(null);
      setSlot({
        status: 'uploading',
        progress: 5,
        filename: file.name,
        sizeBytes: file.size,
        summary: null,
        errorMessage: null,
      });

      try {
        const wsId = await ensureWorkspace();
        const summary = await uploadWorkbookToWorkspace(wsId, slot, file, (pct) => {
          setSlot((prev) =>
            prev.status === 'uploading' ? { ...prev, progress: pct } : prev
          );
        });

        setSlot({
          status: 'ready',
          progress: 100,
          filename: summary.original_filename,
          sizeBytes: summary.size_bytes,
          summary,
          errorMessage: null,
        });

        const defaultSheet = summary.selected_sheet ?? summary.sheets[0]?.name ?? '';
        if (slot === 'file_a') {
          setSheetA(defaultSheet);
        } else {
          setSheetB(defaultSheet);
        }
        resetDownstreamConfig();
      } catch (err) {
        const apiErr = err instanceof ApiClientError ? err : null;
        if (apiErr?.code === 'WORKSPACE_EXPIRED') {
          setWorkspaceId(null);
          setWorkspaceError(apiErr.message);
        }
        setSlot({
          status: 'error',
          progress: 0,
          filename: file.name,
          sizeBytes: file.size,
          summary: null,
          errorMessage:
            err instanceof Error ? err.message : 'Unable to upload workbook.',
        });
      }
    },
    [ensureWorkspace, resetDownstreamConfig]
  );

  const handleRemoveSlot = useCallback(
    async (slot: WorkbookSlot) => {
      const currentSlot = slot === 'file_a' ? slotA : slotB;
      const setSlot = slot === 'file_a' ? setSlotA : setSlotB;

      if (workspaceId && currentSlot.summary?.workbook_id) {
        try {
          await deleteWorkbookFromWorkspace(
            workspaceId,
            currentSlot.summary.workbook_id
          );
        } catch (err) {
          if (err instanceof ApiClientError && err.code === 'WORKSPACE_EXPIRED') {
            setWorkspaceError(err.message);
          }
        }
      }

      setSlot(EMPTY_SLOT_STATE);
      if (slot === 'file_a') setSheetA('');
      else setSheetB('');
      setPreviewData(null);
      resetDownstreamConfig();
    },
    [resetDownstreamConfig, slotA, slotB, workspaceId]
  );

  // Fetch paginated preview when Step 3 is active or sheet/page/search changes
  useEffect(() => {
    if (activeStep !== 3 || !workspaceId) return;
    const targetSlot = previewTab === 'file_a' ? slotA : slotB;
    const targetSheet = previewTab === 'file_a' ? sheetA : sheetB;
    if (targetSlot.status !== 'ready' || !targetSlot.summary) return;

    let cancelled = false;
    setPreviewLoading(true);
    setPreviewError(null);

    getWorkbookPreview(workspaceId, targetSlot.summary.workbook_id, {
      sheetName: targetSheet || undefined,
      page: previewPage,
      pageSize: 50,
      search: previewSearch,
    })
      .then((res) => {
        if (!cancelled) setPreviewData(res);
      })
      .catch((err) => {
        if (cancelled) return;
        const msg =
          err instanceof Error ? err.message : 'Failed to load worksheet preview.';
        if (err instanceof ApiClientError && err.code === 'WORKSPACE_EXPIRED') {
          setWorkspaceError(msg);
        }
        setPreviewError(msg);
      })
      .finally(() => {
        if (!cancelled) setPreviewLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [activeStep, previewTab, previewPage, previewSearch, sheetA, sheetB, slotA, slotB, workspaceId]);

  const handleFetchSuggestions = useCallback(async () => {
    if (!workspaceId || !bothSheetsValid) return;
    setLoadingSuggestions(true);
    setWorkspaceError(null);

    try {
      const res = await getMappingSuggestions(workspaceId, sheetA, sheetB);
      const autoConfirmed: ColumnMapping[] = [];
      const needsConfirm: MappingSuggestion[] = [];

      for (const sug of res.suggestions) {
        if (!sug.requires_confirmation && sug.confidence === 'exact_normalized') {
          autoConfirmed.push({
            source_column: sug.source_column,
            target_column: sug.target_column,
            is_identifier: false,
            compare_values: true,
          });
        } else {
          needsConfirm.push(sug);
        }
      }

      setMappings(autoConfirmed);
      setPendingSuggestions(needsConfirm);
      setSavedValidation(null);
    } catch (err) {
      setWorkspaceError(
        err instanceof Error
          ? err.message
          : 'Failed to generate header mapping suggestions.'
      );
    } finally {
      setLoadingSuggestions(false);
    }
  }, [bothSheetsValid, sheetA, sheetB, workspaceId]);

  // Automatically suggest headers once when entering Step 4 with empty mappings
  useEffect(() => {
    if (
      activeStep === 4 &&
      bothSheetsValid &&
      mappings.length === 0 &&
      pendingSuggestions.length === 0 &&
      !loadingSuggestions
    ) {
      void handleFetchSuggestions();
    }
  }, [
    activeStep,
    bothSheetsValid,
    handleFetchSuggestions,
    loadingSuggestions,
    mappings.length,
    pendingSuggestions.length,
  ]);

  const handleConfirmSuggestion = (sug: MappingSuggestion) => {
    const alreadyMapped = mappings.some(
      (m) =>
        m.source_column === sug.source_column ||
        m.target_column === sug.target_column
    );
    if (!alreadyMapped) {
      setMappings((prev) => [
        ...prev,
        {
          source_column: sug.source_column,
          target_column: sug.target_column,
          is_identifier: false,
          compare_values: true,
        },
      ]);
    }
    setPendingSuggestions((prev) =>
      prev.filter(
        (item) =>
          !(
            item.source_column === sug.source_column &&
            item.target_column === sug.target_column
          )
      )
    );
  };

  const handleDismissSuggestion = (sug: MappingSuggestion) => {
    setPendingSuggestions((prev) =>
      prev.filter(
        (item) =>
          !(
            item.source_column === sug.source_column &&
            item.target_column === sug.target_column
          )
      )
    );
  };

  const handleMappingsChange = (next: ColumnMapping[]) => {
    setMappings(next);
    const nextSources = new Set(next.map((m) => m.source_column));
    setIdentifierColumns((prev) => prev.filter((col) => nextSources.has(col)));
    setComparedFields((prev) => prev.filter((col) => nextSources.has(col)));
    setSavedValidation(null);
  };

  const handleToggleIdentifierColumn = (colKey: string) => {
    setSavedValidation(null);
    if (identifierMode === 'single') {
      setIdentifierColumns([colKey]);
      setComparedFields((prev) => prev.filter((c) => c !== colKey));
      return;
    }

    setIdentifierColumns((prev) => {
      const exists = prev.includes(colKey);
      const next = exists ? prev.filter((c) => c !== colKey) : [...prev, colKey];
      if (!exists) {
        setComparedFields((cf) => cf.filter((c) => c !== colKey));
      }
      return next;
    });
  };

  const handleIdentifierModeChange = (mode: IdentifierMode) => {
    setIdentifierMode(mode);
    setSavedValidation(null);
    if (mode === 'single' && identifierColumns.length > 1) {
      setIdentifierColumns([identifierColumns[0]]);
    }
  };

  const availableCompareMappings = useMemo(
    () => mappings.filter((m) => !identifierColumns.includes(m.source_column)),
    [identifierColumns, mappings]
  );

  const handleToggleCompareField = (colKey: string) => {
    setSavedValidation(null);
    setComparedFields((prev) =>
      prev.includes(colKey) ? prev.filter((c) => c !== colKey) : [...prev, colKey]
    );
  };

  const handleSaveConfiguration = async (): Promise<boolean> => {
    if (!workspaceId) return false;
    setSavingConfig(true);
    setConfigError(null);

    const idSet = new Set(identifierColumns);
    const compareSet = new Set(comparedFields);

    const enrichedMappings: ColumnMapping[] = mappings.map((m) => ({
      source_column: m.source_column,
      target_column: m.target_column,
      is_identifier: idSet.has(m.source_column),
      compare_values: compareSet.has(m.source_column),
    }));

    try {
      const response = await saveWorkspaceConfiguration(workspaceId, {
        file_a_sheet: sheetA,
        file_b_sheet: sheetB,
        identifier_mode: identifierMode,
        identifier_columns: identifierColumns,
        column_mappings: enrichedMappings,
        compared_fields: comparedFields,
        require_field_comparison:
          requireFieldComparison && availableCompareMappings.length > 0,
        case_sensitive_ids: caseSensitiveIds,
        trim_whitespace: trimWhitespace,
      });
      setSavedValidation(response);
      return true;
    } catch (err) {
      const msg =
        err instanceof ApiClientError && err.details.length > 0
          ? `${err.message} (${err.details.map((d) => d.issue).join(' ')})`
          : err instanceof Error
            ? err.message
            : 'Configuration validation failed.';
      setConfigError(msg);
      if (err instanceof ApiClientError && err.code === 'WORKSPACE_EXPIRED') {
        setWorkspaceError(err.message);
      }
      return false;
    } finally {
      setSavingConfig(false);
    }
  };

  const handleExecuteComparison = async () => {
    if (!workspaceId) return;
    setExecutingComparison(true);
    setConfigError(null);

    try {
      if (!savedValidation) {
        const ok = await handleSaveConfiguration();
        if (!ok) return;
      }
      const result = await executeComparison(workspaceId, fieldRules);
      navigate(`/workspaces/${workspaceId}/comparisons/${result.comparison_id}`);
    } catch (err) {
      const msg =
        err instanceof ApiClientError && err.details.length > 0
          ? `${err.message} (${err.details.map((d) => d.issue).join(' ')})`
          : err instanceof Error
            ? err.message
            : 'Comparison execution failed.';
      setConfigError(msg);
      if (err instanceof ApiClientError && err.code === 'WORKSPACE_EXPIRED') {
        setWorkspaceError(err.message);
      }
    } finally {
      setExecutingComparison(false);
    }
  };

  const disabledCompareFields = useMemo(
    () =>
      availableCompareMappings
        .map((m) => m.source_column)
        .filter((col) => !comparedFields.includes(col)),
    [availableCompareMappings, comparedFields]
  );

  const step6Valid =
    !requireFieldComparison ||
    availableCompareMappings.length === 0 ||
    comparedFields.length > 0;

  const canAdvanceFromStep = (step: number): boolean => {
    if (step === 1) return bothUploaded;
    if (step === 2) return bothSheetsValid;
    if (step === 3) return bothSheetsValid;
    if (step === 4) return hasValidMappings;
    if (step === 5) return hasValidIdentifiers;
    if (step === 6) return hasValidIdentifiers && step6Valid;
    return false;
  };

  return (
    <div className="space-y-6 animate-fade-up">
      {/* Workspace Expiration / Global Error Banner */}
      {workspaceError && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-red-300 bg-red-50/80 px-5 py-4 text-xs text-red-800 dark:border-red-500/35 dark:bg-red-500/12 dark:text-red-200">
          <div className="flex items-start gap-2.5">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-600 dark:text-rose-400" />
            <div>
              <p className="font-semibold">Workspace Notice</p>
              <p className="mt-0.5">{workspaceError}</p>
            </div>
          </div>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={handleResetWorkspace}
            icon={<RotateCcw className="h-3.5 w-3.5" />}
          >
            Reset Workspace
          </Button>
        </div>
      )}

      {/* 7-Step Interactive Progress Bar */}
      <Card>
        <CardContent className="py-4">
          <div className="flex items-center justify-between gap-2 pb-3">
            <div className="flex items-center gap-2 text-xs text-zinc-500 dark:text-zinc-400">
              <ShieldCheck className="h-4 w-4 text-red-500" />
              <span>
                {workspaceId ? (
                  <>
                    Isolated Workspace:{' '}
                    <code className="font-mono text-zinc-800 dark:text-zinc-200">
                      {workspaceId}
                    </code>
                  </>
                ) : (
                  'Isolated temporary workspace initializes automatically upon upload'
                )}
              </span>
            </div>
            {workspaceId && (
              <Button
                type="button"
                variant="ghost"
                size="sm"
                onClick={handleResetWorkspace}
                icon={<RotateCcw className="h-3.5 w-3.5" />}
              >
                New Session
              </Button>
            )}
          </div>

          <ol className="grid grid-cols-2 gap-2 sm:grid-cols-4 lg:grid-cols-7">
            {STEPS.map((step) => {
              const Icon = step.icon;
              const isActive = activeStep === step.id;
              const isCompleted = activeStep > step.id && step.id <= maxReachableStep;
              const isUnlocked = step.id <= maxReachableStep;

              return (
                <li key={step.id}>
                  <button
                    type="button"
                    disabled={!isUnlocked}
                    onClick={() => isUnlocked && setActiveStep(step.id)}
                    className={cn(
                      'flex w-full items-center gap-2 rounded-xl border px-3 py-2.5 text-left text-xs transition-all duration-150',
                      isActive
                        ? 'border-red-500 bg-gradient-to-r from-red-500/12 via-rose-500/8 to-transparent text-red-700 shadow-xs dark:border-rose-500/60 dark:text-rose-300'
                        : isCompleted
                          ? 'border-emerald-500/30 bg-emerald-50/50 text-emerald-800 hover:bg-emerald-50 dark:border-emerald-500/25 dark:bg-emerald-500/10 dark:text-emerald-300 cursor-pointer'
                          : isUnlocked
                            ? 'border-zinc-200 bg-white text-zinc-700 hover:bg-zinc-50 dark:border-zinc-800 dark:bg-zinc-900/70 dark:text-zinc-300 cursor-pointer'
                            : 'border-zinc-200/60 bg-zinc-50/50 text-zinc-400 opacity-60 cursor-not-allowed dark:border-zinc-800/60 dark:bg-zinc-950/40 dark:text-zinc-600'
                    )}
                  >
                    <span
                      className={cn(
                        'flex h-6 w-6 shrink-0 items-center justify-center rounded-lg font-mono text-[11px] font-semibold',
                        isActive
                          ? 'bg-red-600 text-white'
                          : isCompleted
                            ? 'bg-emerald-600 text-white'
                            : 'bg-zinc-200/80 text-zinc-600 dark:bg-zinc-800 dark:text-zinc-400'
                      )}
                    >
                      {isCompleted ? <Check className="h-3.5 w-3.5" /> : step.id}
                    </span>
                    <div className="min-w-0">
                      <span className="block truncate font-medium">{step.short}</span>
                    </div>
                    <Icon className="ml-auto hidden h-3.5 w-3.5 shrink-0 opacity-60 xl:block" />
                  </button>
                </li>
              );
            })}
          </ol>
        </CardContent>
      </Card>

      {/* STEP 1: UPLOAD WORKBOOKS */}
      {activeStep === 1 && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
            <WorkbookDropzone
              slotLabel="NOVEMBER / FILE A"
              periodTitle="Baseline Period Workbook"
              exampleHint="e.g., November_Registry.xlsx"
              maxSizeMb={maxSizeMb}
              slotState={slotA}
              onUploadFile={(file) => void handleUploadSlot('file_a', file)}
              onRemoveFile={() => void handleRemoveSlot('file_a')}
            />

            <WorkbookDropzone
              slotLabel="DECEMBER / FILE B"
              periodTitle="Target Period Workbook"
              exampleHint="e.g., December_Registry.xlsx"
              maxSizeMb={maxSizeMb}
              slotState={slotB}
              onUploadFile={(file) => void handleUploadSlot('file_b', file)}
              onRemoveFile={() => void handleRemoveSlot('file_b')}
            />
          </div>
        </div>
      )}

      {/* STEP 2: SELECT WORKSHEETS */}
      {activeStep === 2 && (
        <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
          {[
            {
              label: 'NOVEMBER / FILE A',
              workbook: slotA.summary,
              selectedSheet: sheetA,
              onSelectSheet: (val: string) => {
                setSheetA(val);
                setPreviewPage(1);
                resetDownstreamConfig();
              },
            },
            {
              label: 'DECEMBER / FILE B',
              workbook: slotB.summary,
              selectedSheet: sheetB,
              onSelectSheet: (val: string) => {
                setSheetB(val);
                setPreviewPage(1);
                resetDownstreamConfig();
              },
            },
          ].map((item) => {
            const activeSummary = item.workbook?.sheets.find(
              (s) => s.name === item.selectedSheet
            );

            return (
              <Card key={item.label}>
                <CardHeader>
                  <div>
                    <span className="font-mono text-[10px] font-semibold uppercase tracking-widest text-red-600 dark:text-rose-400">
                      {item.label}
                    </span>
                    <CardTitle className="mt-0.5">
                      {item.workbook?.original_filename ?? 'Workbook'}
                    </CardTitle>
                    <CardDescription>
                      Choose which worksheet to inspect and compare.
                    </CardDescription>
                  </div>
                  <Badge tone="neutral">
                    {item.workbook?.sheet_count ?? 0} sheets
                  </Badge>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div>
                    <label
                      htmlFor={`sheet-select-${item.label}`}
                      className="mb-1.5 block text-xs font-medium text-zinc-700 dark:text-zinc-300"
                    >
                      Worksheet
                    </label>
                    <select
                      id={`sheet-select-${item.label}`}
                      value={item.selectedSheet}
                      onChange={(e) => item.onSelectSheet(e.target.value)}
                      className="h-10 w-full rounded-xl border border-zinc-200 bg-white px-3.5 text-sm font-medium text-zinc-900 focus:border-red-500 focus:outline-none dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-100"
                    >
                      {item.workbook?.sheets.map((sheet) => (
                        <option key={sheet.name} value={sheet.name}>
                          {sheet.name} ({sheet.row_count} rows · {sheet.column_count} cols)
                        </option>
                      ))}
                    </select>
                  </div>

                  {activeSummary && (
                    <div className="space-y-3 rounded-xl border border-zinc-200/80 bg-zinc-50/80 p-4 text-xs dark:border-zinc-800 dark:bg-zinc-950/50">
                      <div className="grid grid-cols-3 gap-2">
                        <div>
                          <span className="text-zinc-500 dark:text-zinc-400">Rows</span>
                          <p className="mt-0.5 font-mono text-sm font-semibold text-zinc-950 dark:text-white">
                            {activeSummary.row_count.toLocaleString()}
                          </p>
                        </div>
                        <div>
                          <span className="text-zinc-500 dark:text-zinc-400">Columns</span>
                          <p className="mt-0.5 font-mono text-sm font-semibold text-zinc-950 dark:text-white">
                            {activeSummary.column_count}
                          </p>
                        </div>
                        <div>
                          <span className="text-zinc-500 dark:text-zinc-400">Header Row</span>
                          <p className="mt-0.5 font-mono text-sm font-semibold text-zinc-950 dark:text-white">
                            {activeSummary.header_row_number ?? '—'}
                          </p>
                        </div>
                      </div>

                      {activeSummary.headers.length > 0 && (
                        <div>
                          <p className="text-[11px] font-medium text-zinc-500 dark:text-zinc-400">
                            Detected Headers:
                          </p>
                          <div className="mt-1.5 flex flex-wrap gap-1.5">
                            {activeSummary.headers.map((h) => (
                              <Badge
                                key={h.key}
                                tone={
                                  h.is_missing_header
                                    ? 'rose'
                                    : h.is_duplicate
                                      ? 'amber'
                                      : 'neutral'
                                }
                              >
                                {h.key}
                              </Badge>
                            ))}
                          </div>
                        </div>
                      )}

                      {activeSummary.warnings.length > 0 && (
                        <div className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50/70 p-2.5 text-amber-900 dark:border-amber-500/25 dark:bg-amber-500/10 dark:text-amber-300">
                          <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                          <span>{activeSummary.warnings.join(' ')}</span>
                        </div>
                      )}
                    </div>
                  )}
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}

      {/* STEP 3: PREVIEW DATA */}
      {activeStep === 3 && (
        <Card>
          <CardHeader className="flex-col gap-4 sm:flex-row sm:items-center">
            <div>
              <CardTitle>Actual Workbook Data Preview</CardTitle>
              <CardDescription>
                Inspecting live paginated rows (50/page) from the uploaded Excel files. Leading zeros are preserved.
              </CardDescription>
            </div>
            <div className="flex items-center gap-2 rounded-xl border border-zinc-200 bg-zinc-100/80 p-1 dark:border-zinc-800 dark:bg-zinc-950">
              <button
                type="button"
                onClick={() => {
                  setPreviewTab('file_a');
                  setPreviewPage(1);
                }}
                className={cn(
                  'rounded-lg px-3 py-1.5 text-xs font-semibold transition-all cursor-pointer',
                  previewTab === 'file_a'
                    ? 'bg-white text-red-600 shadow-2xs dark:bg-zinc-900 dark:text-rose-400'
                    : 'text-zinc-600 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-zinc-200'
                )}
              >
                November / File A ({sheetA})
              </button>
              <button
                type="button"
                onClick={() => {
                  setPreviewTab('file_b');
                  setPreviewPage(1);
                }}
                className={cn(
                  'rounded-lg px-3 py-1.5 text-xs font-semibold transition-all cursor-pointer',
                  previewTab === 'file_b'
                    ? 'bg-white text-red-600 shadow-2xs dark:bg-zinc-900 dark:text-rose-400'
                    : 'text-zinc-600 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-zinc-200'
                )}
              >
                December / File B ({sheetB})
              </button>
            </div>
          </CardHeader>
          <CardContent>
            <WorkbookPreviewTable
              preview={previewData}
              loading={previewLoading}
              error={previewError}
              searchQuery={previewSearch}
              onSearchChange={(q) => {
                setPreviewSearch(q);
                setPreviewPage(1);
              }}
              onPageChange={(nextPage) => setPreviewPage(nextPage)}
            />
          </CardContent>
        </Card>
      )}

      {/* STEP 4: MAP COLUMNS */}
      {activeStep === 4 && (
        <Card>
          <CardHeader>
            <div>
              <CardTitle>Column Mapping (File A &rarr; File B)</CardTitle>
              <CardDescription>
                Pair corresponding columns across differently named headers. Ambiguous matches always require your confirmation.
              </CardDescription>
            </div>
            <Badge tone={hasValidMappings ? 'emerald' : 'amber'}>
              {mappings.length} pair{mappings.length === 1 ? '' : 's'} mapped
            </Badge>
          </CardHeader>
          <CardContent>
            <ColumnMappingEditor
              headersA={sheetASummary?.headers ?? []}
              headersB={sheetBSummary?.headers ?? []}
              mappings={mappings}
              pendingConfirmations={pendingSuggestions}
              onChangeMappings={handleMappingsChange}
              onConfirmSuggestion={handleConfirmSuggestion}
              onDismissSuggestion={handleDismissSuggestion}
              onAutoSuggest={() => void handleFetchSuggestions()}
              loadingSuggestions={loadingSuggestions}
            />
          </CardContent>
        </Card>
      )}

      {/* STEP 5: CONFIGURE IDENTIFICATION */}
      {activeStep === 5 && (
        <Card>
          <CardHeader>
            <div>
              <CardTitle>Record Identification Configuration</CardTitle>
              <CardDescription>
                Select a single column or multiple columns (composite key) to uniquely identify records across both workbooks.
              </CardDescription>
            </div>
            <Badge tone={hasValidIdentifiers ? 'emerald' : 'amber'}>
              {identifierMode === 'single' ? 'Single Key' : 'Composite Key'}
            </Badge>
          </CardHeader>
          <CardContent className="space-y-6">
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              <button
                type="button"
                onClick={() => handleIdentifierModeChange('single')}
                className={cn(
                  'flex items-start gap-3 rounded-xl border p-4 text-left transition-all cursor-pointer',
                  identifierMode === 'single'
                    ? 'border-red-500 bg-red-50/60 ring-1 ring-red-500/25 dark:border-rose-500/70 dark:bg-red-500/10'
                    : 'border-zinc-200 hover:bg-zinc-50 dark:border-zinc-800 dark:hover:bg-zinc-900'
                )}
              >
                <KeyRound className="mt-0.5 h-5 w-5 shrink-0 text-red-600 dark:text-rose-400" />
                <div>
                  <p className="text-sm font-semibold text-zinc-950 dark:text-zinc-100">
                    Single-Column Identification
                  </p>
                  <p className="mt-1 text-xs text-zinc-500 dark:text-zinc-400">
                    Choose 1 mapped column pair (e.g., <code className="font-mono">RC Number</code>).
                  </p>
                </div>
              </button>

              <button
                type="button"
                onClick={() => handleIdentifierModeChange('composite')}
                className={cn(
                  'flex items-start gap-3 rounded-xl border p-4 text-left transition-all cursor-pointer',
                  identifierMode === 'composite'
                    ? 'border-red-500 bg-red-50/60 ring-1 ring-red-500/25 dark:border-rose-500/70 dark:bg-red-500/10'
                    : 'border-zinc-200 hover:bg-zinc-50 dark:border-zinc-800 dark:hover:bg-zinc-900'
                )}
              >
                <Layers className="mt-0.5 h-5 w-5 shrink-0 text-rose-500 dark:text-rose-400" />
                <div>
                  <p className="text-sm font-semibold text-zinc-950 dark:text-zinc-100">
                    Composite-Key Identification
                  </p>
                  <p className="mt-1 text-xs text-zinc-500 dark:text-zinc-400">
                    Combine 2 or more mapped columns (e.g., <code className="font-mono">RC Number + Chassis Number</code>).
                  </p>
                </div>
              </button>
            </div>

            <div>
              <p className="mb-2.5 text-xs font-semibold text-zinc-700 dark:text-zinc-300">
                Select {identifierMode === 'single' ? '1 identification column pair' : '2 or more identification column pairs'}:
              </p>
              <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
                {mappings.map((m) => {
                  const selected = identifierColumns.includes(m.source_column);
                  return (
                    <button
                      key={m.source_column}
                      type="button"
                      onClick={() => handleToggleIdentifierColumn(m.source_column)}
                      className={cn(
                        'flex items-center justify-between gap-2 rounded-xl border px-3.5 py-3 text-left text-xs transition-all cursor-pointer',
                        selected
                          ? 'border-red-500 bg-red-50/70 text-red-800 ring-1 ring-red-500/20 dark:border-rose-500/60 dark:bg-red-500/12 dark:text-rose-200'
                          : 'border-zinc-200 bg-zinc-50/70 text-zinc-700 hover:bg-zinc-100 dark:border-zinc-800 dark:bg-zinc-950/60 dark:text-zinc-300 dark:hover:bg-zinc-900'
                      )}
                    >
                      <div className="min-w-0">
                        <p className="truncate font-mono font-semibold">
                          {m.source_column}
                        </p>
                        <p className="truncate font-mono text-[10px] opacity-75">
                          &rarr; {m.target_column}
                        </p>
                      </div>
                      <span
                        className={cn(
                          'flex h-5 w-5 shrink-0 items-center justify-center rounded-md border',
                          selected
                            ? 'border-red-600 bg-red-600 text-white'
                            : 'border-zinc-300 dark:border-zinc-700'
                        )}
                      >
                        {selected && <Check className="h-3 w-3" />}
                      </span>
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="flex flex-wrap gap-6 border-t border-zinc-100 pt-4 text-xs dark:border-zinc-800">
              <label className="inline-flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={trimWhitespace}
                  onChange={(e) => {
                    setTrimWhitespace(e.target.checked);
                    setSavedValidation(null);
                  }}
                  className="h-4 w-4 accent-red-600"
                />
                <span className="text-zinc-700 dark:text-zinc-300">
                  Trim leading/trailing whitespace on keys
                </span>
              </label>

              <label className="inline-flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={caseSensitiveIds}
                  onChange={(e) => {
                    setCaseSensitiveIds(e.target.checked);
                    setSavedValidation(null);
                  }}
                  className="h-4 w-4 accent-red-600"
                />
                <span className="text-zinc-700 dark:text-zinc-300">
                  Case-sensitive identifier matching
                </span>
              </label>
            </div>
          </CardContent>
        </Card>
      )}

      {/* STEP 6: SELECT COMPARISON FIELDS */}
      {activeStep === 6 && (
        <Card>
          <CardHeader>
            <div>
              <CardTitle>Field Comparison Selection</CardTitle>
              <CardDescription>
                Enable or disable individual fields (such as <code className="font-mono">ISSUED_DT</code>) for value-change detection. Disabled fields stay preserved in audit details and reports.
              </CardDescription>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone={step6Valid ? 'crimson' : 'rose'}>
                {comparedFields.length} of {availableCompareMappings.length} selected
              </Badge>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => {
                  setComparedFields(
                    availableCompareMappings.map((m) => m.source_column)
                  );
                  setSavedValidation(null);
                }}
              >
                Select All
              </Button>
              <Button
                type="button"
                variant="ghost"
                size="sm"
                onClick={() => {
                  setComparedFields([]);
                  setSavedValidation(null);
                }}
              >
                Clear All
              </Button>
            </div>
          </CardHeader>
          <CardContent className="space-y-5">
            <div className="rounded-xl border border-zinc-200/80 bg-zinc-50/70 px-4 py-3 text-xs dark:border-zinc-800 dark:bg-zinc-950/60">
              <span className="font-semibold text-zinc-800 dark:text-zinc-200">
                Protected Identification Keys (always active for matching):{' '}
              </span>
              <span className="font-mono text-red-600 dark:text-rose-400">
                {identifierColumns.join(' + ')}
              </span>
            </div>

            {availableCompareMappings.length === 0 ? (
              <p className="text-xs text-zinc-500 dark:text-zinc-400">
                All mapped columns are currently assigned as identification keys. You can map additional columns in Step 4 or proceed with presence-only comparison.
              </p>
            ) : (
              <>
                <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
                  {availableCompareMappings.map((m) => {
                    const selected = comparedFields.includes(m.source_column);
                    return (
                      <button
                        key={m.source_column}
                        type="button"
                        onClick={() => handleToggleCompareField(m.source_column)}
                        className={cn(
                          'flex items-center justify-between gap-2 rounded-xl border px-3.5 py-3 text-left text-xs transition-all cursor-pointer',
                          selected
                            ? 'border-emerald-500/60 bg-emerald-50/70 text-emerald-900 dark:border-emerald-500/40 dark:bg-emerald-500/12 dark:text-emerald-200'
                            : 'border-zinc-200 bg-white text-zinc-700 hover:bg-zinc-50 dark:border-zinc-800 dark:bg-zinc-900/60 dark:text-zinc-300 dark:hover:bg-zinc-900'
                        )}
                      >
                        <div className="min-w-0">
                          <p className="truncate font-mono font-semibold">
                            {m.source_column}
                          </p>
                          <p className="truncate font-mono text-[10px] opacity-75">
                            &harr; {m.target_column} · {selected ? 'Enabled' : 'Disabled (Audit Only)'}
                          </p>
                        </div>
                        <span
                          className={cn(
                            'flex h-5 w-5 shrink-0 items-center justify-center rounded-md border',
                            selected
                              ? 'border-emerald-600 bg-emerald-600 text-white'
                              : 'border-zinc-300 dark:border-zinc-700'
                          )}
                        >
                          {selected && <Check className="h-3 w-3" />}
                        </span>
                      </button>
                    );
                  })}
                </div>

                <div className="flex flex-wrap items-center justify-between gap-3 border-t border-zinc-100 pt-4 text-xs dark:border-zinc-800">
                  <label className="inline-flex items-center gap-2 text-zinc-700 dark:text-zinc-300 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={requireFieldComparison}
                      onChange={(e) => {
                        setRequireFieldComparison(e.target.checked);
                        setSavedValidation(null);
                      }}
                      className="h-4 w-4 accent-red-600"
                    />
                    <span>
                      Require at least one comparison field for field-level change detection
                    </span>
                  </label>
                  {disabledCompareFields.length > 0 && (
                    <span className="text-zinc-500 dark:text-zinc-400">
                      Disabled ({disabledCompareFields.length}):{' '}
                      <code className="font-mono">{disabledCompareFields.join(', ')}</code>
                    </span>
                  )}
                </div>

                {!step6Valid && (
                  <div className="rounded-xl border border-red-300 bg-red-50/70 px-4 py-3 text-xs font-medium text-red-700 dark:border-red-500/30 dark:bg-red-500/10 dark:text-red-300">
                    Select at least one comparison field above, or uncheck field-level change detection for presence-only comparison.
                  </div>
                )}
              </>
            )}
          </CardContent>
        </Card>
      )}

      {/* STEP 7: REVIEW & VALIDATE CONFIGURATION */}
      {activeStep === 7 && (
        <Card>
          <CardHeader>
            <div>
              <CardTitle>Review &amp; Validate Configuration</CardTitle>
              <CardDescription>
                Verify selected worksheets, mapped pairs, identification keys, and comparison fields before saving.
              </CardDescription>
            </div>
            <Badge tone={savedValidation ? 'emerald' : 'crimson'}>
              {savedValidation ? 'Validated & Saved' : 'Ready to Validate'}
            </Badge>
          </CardHeader>
          <CardContent className="space-y-6">
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              <div className="rounded-xl border border-zinc-200/80 bg-zinc-50/80 p-4 text-xs dark:border-zinc-800 dark:bg-zinc-950/60">
                <p className="font-mono text-[10px] font-semibold uppercase tracking-widest text-red-600 dark:text-rose-400">
                  November / File A
                </p>
                <p className="mt-1 font-semibold text-zinc-950 dark:text-zinc-100">
                  {slotA.summary?.original_filename}
                </p>
                <p className="mt-0.5 text-zinc-500 dark:text-zinc-400">
                  Worksheet: <strong className="text-zinc-800 dark:text-zinc-200">{sheetA}</strong> ({sheetASummary?.row_count ?? 0} rows)
                </p>
              </div>

              <div className="rounded-xl border border-zinc-200/80 bg-zinc-50/80 p-4 text-xs dark:border-zinc-800 dark:bg-zinc-950/60">
                <p className="font-mono text-[10px] font-semibold uppercase tracking-widest text-red-600 dark:text-rose-400">
                  December / File B
                </p>
                <p className="mt-1 font-semibold text-zinc-950 dark:text-zinc-100">
                  {slotB.summary?.original_filename}
                </p>
                <p className="mt-0.5 text-zinc-500 dark:text-zinc-400">
                  Worksheet: <strong className="text-zinc-800 dark:text-zinc-200">{sheetB}</strong> ({sheetBSummary?.row_count ?? 0} rows)
                </p>
              </div>
            </div>

            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              <div className="rounded-xl border border-zinc-200/80 p-4 text-xs dark:border-zinc-800">
                <p className="font-semibold text-zinc-900 dark:text-zinc-100">
                  Identification Keys ({identifierMode})
                </p>
                <ul className="mt-2 space-y-1 font-mono text-zinc-700 dark:text-zinc-300">
                  {identifierColumns.map((idCol) => {
                    const pair = mappings.find((m) => m.source_column === idCol);
                    return (
                      <li key={idCol}>
                        {idCol} &harr; {pair?.target_column ?? '—'}
                      </li>
                    );
                  })}
                </ul>
              </div>

              <div className="rounded-xl border border-zinc-200/80 p-4 text-xs dark:border-zinc-800">
                <p className="font-semibold text-zinc-900 dark:text-zinc-100">
                  Comparison Fields ({comparedFields.length} enabled / {disabledCompareFields.length} disabled)
                </p>
                {comparedFields.length === 0 ? (
                  <p className="mt-2 text-zinc-500 dark:text-zinc-400">
                    None selected (presence/identification check only).
                  </p>
                ) : (
                  <ul className="mt-2 space-y-1 font-mono text-zinc-700 dark:text-zinc-300">
                    {comparedFields.map((field) => {
                      const pair = mappings.find((m) => m.source_column === field);
                      return (
                        <li key={field}>
                          {field} &harr; {pair?.target_column ?? '—'}
                        </li>
                      );
                    })}
                  </ul>
                )}
                {disabledCompareFields.length > 0 && (
                  <p className="mt-3 text-[11px] text-zinc-500 dark:text-zinc-400">
                    Disabled (preserved in audit, excluded from CHANGED):{' '}
                    <span className="font-mono">{disabledCompareFields.join(', ')}</span>
                  </p>
                )}
              </div>
            </div>

            <div className="rounded-xl border border-zinc-200/80 bg-zinc-50/70 p-4 text-xs dark:border-zinc-800 dark:bg-zinc-950/60">
              <p className="font-semibold text-zinc-900 dark:text-zinc-100">
                Field Value Comparison Rules
              </p>
              <div className="mt-3 flex flex-wrap gap-x-6 gap-y-2.5">
                {[
                  {
                    key: 'trim_field_whitespace' as const,
                    label: 'Trim surrounding whitespace',
                  },
                  {
                    key: 'case_sensitive_values' as const,
                    label: 'Case-sensitive field values',
                  },
                  {
                    key: 'normalize_dates' as const,
                    label: 'Normalize equivalent date formats (ISO)',
                  },
                  {
                    key: 'normalize_numeric_values' as const,
                    label: 'Normalize equivalent decimals (e.g. 1500 vs 1500.0)',
                  },
                  {
                    key: 'treat_blank_and_null_equal' as const,
                    label: 'Treat blank and null cells equal',
                  },
                ].map((opt) => (
                  <label
                    key={opt.key}
                    className="inline-flex items-center gap-2 text-zinc-700 dark:text-zinc-300 cursor-pointer"
                  >
                    <input
                      type="checkbox"
                      checked={fieldRules[opt.key]}
                      onChange={(e) =>
                        setFieldRules((prev) => ({
                          ...prev,
                          [opt.key]: e.target.checked,
                        }))
                      }
                      className="h-4 w-4 accent-red-600"
                    />
                    <span>{opt.label}</span>
                  </label>
                ))}
              </div>
            </div>

            {configError && (
              <div className="rounded-xl border border-red-300 bg-red-50/70 px-4 py-3 text-xs font-medium text-red-700 dark:border-red-500/30 dark:bg-red-500/10 dark:text-red-300">
                {configError}
              </div>
            )}

            {savedValidation && (
              <div className="space-y-2 rounded-xl border border-emerald-500/35 bg-emerald-50/70 px-4 py-3.5 text-xs text-emerald-900 dark:border-emerald-500/25 dark:bg-emerald-500/10 dark:text-emerald-200">
                <div className="flex items-center gap-2 font-semibold">
                  <CheckCircle2 className="h-4 w-4 text-emerald-600 dark:text-emerald-400" />
                  <span>
                    Configuration validated and saved in isolated workspace!
                  </span>
                </div>
                <p className="text-emerald-800/80 dark:text-emerald-300/80">
                  Both workbooks, worksheet selections, column pairings, identification keys, and comparison fields are verified and ready for comparison execution.
                </p>
                {savedValidation.warnings.length > 0 && (
                  <ul className="list-disc pl-5 text-amber-800 dark:text-amber-300">
                    {savedValidation.warnings.map((w) => (
                      <li key={w}>{w}</li>
                    ))}
                  </ul>
                )}
              </div>
            )}

            <div className="flex flex-wrap items-center justify-end gap-3 border-t border-zinc-100 pt-4 dark:border-zinc-800">
              <Button
                type="button"
                variant="outline"
                onClick={() => void handleSaveConfiguration()}
                disabled={savingConfig || executingComparison}
              >
                {savingConfig
                  ? 'Validating Configuration...'
                  : 'Validate & Save Configuration'}
              </Button>
              <Button
                type="button"
                onClick={() => void handleExecuteComparison()}
                disabled={savingConfig || executingComparison}
                icon={<GitCompareArrows className="h-4 w-4" />}
              >
                {executingComparison
                  ? 'Running Comparison...'
                  : 'Execute Comparison'}
              </Button>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Stepper Footer Navigation */}
      <div className="flex items-center justify-between gap-4 pt-1">
        <Button
          type="button"
          variant="outline"
          disabled={activeStep <= 1}
          onClick={() => setActiveStep((s) => Math.max(1, s - 1))}
          icon={<ArrowLeft className="h-4 w-4" />}
        >
          Back
        </Button>

        {activeStep < 7 && (
          <Button
            type="button"
            disabled={!canAdvanceFromStep(activeStep)}
            onClick={() => setActiveStep((s) => Math.min(7, s + 1))}
          >
            Continue to {STEPS[activeStep]?.short ?? 'Next'}
            <ArrowRight className="h-4 w-4" />
          </Button>
        )}
      </div>
    </div>
  );
}
