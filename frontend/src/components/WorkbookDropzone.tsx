import { useRef, useState } from 'react';
import type { ChangeEvent, DragEvent } from 'react';
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  FileSpreadsheet,
  FolderOpen,
  Layers,
  Loader2,
  RefreshCw,
  Trash2,
  UploadCloud,
} from 'lucide-react';
import type { StagedWorkbookSummary } from '../types/api';
import { cn } from '../utils/cn';
import { Badge } from './ui/Badge';
import { Button } from './ui/Button';
import { TiltSurface } from './ui/TiltSurface';

export interface WorkbookUploadSlotState {
  status: 'idle' | 'uploading' | 'ready' | 'error';
  progress: number;
  filename: string | null;
  sizeBytes: number | null;
  summary: StagedWorkbookSummary | null;
  errorMessage: string | null;
}

interface WorkbookDropzoneProps {
  slotLabel: string;
  periodTitle: string;
  exampleHint: string;
  maxSizeMb?: number;
  slotState: WorkbookUploadSlotState;
  selectedSheet?: string;
  onSheetChange?: (sheetName: string) => void;
  onUploadFile: (file: File) => void;
  onRemoveFile: () => void;
}

function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function WorkbookDropzone({
  slotLabel,
  periodTitle,
  exampleHint,
  maxSizeMb = 25,
  slotState,
  selectedSheet,
  onSheetChange,
  onUploadFile,
  onRemoveFile,
}: WorkbookDropzoneProps) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [isDragging, setIsDragging] = useState(false);

  const handleFiles = (files: FileList | null) => {
    if (!files || files.length === 0) return;
    onUploadFile(files[0]);
  };

  const handleDrop = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    event.stopPropagation();
    setIsDragging(false);
    handleFiles(event.dataTransfer.files);
  };

  const handleDragOver = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    event.stopPropagation();
    if (!isDragging) setIsDragging(true);
  };

  const handleDragLeave = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    event.stopPropagation();
    setIsDragging(false);
  };

  const handleInputChange = (event: ChangeEvent<HTMLInputElement>) => {
    handleFiles(event.target.files);
    event.target.value = '';
  };

  const openFileBrowser = () => {
    inputRef.current?.click();
  };

  const { status, progress, filename, sizeBytes, summary, errorMessage } = slotState;
  const isIdle = status === 'idle';
  const isUploading = status === 'uploading';
  const isReady = status === 'ready' && summary !== null;
  const isError = status === 'error';

  return (
    <TiltSurface maxTiltDeg={3.5} liftPx={4} disabled={isDragging || isUploading}>
      <div
        className={cn(
          'relative overflow-hidden rounded-2xl border bg-white p-6 surface-elevated transition-all duration-200 dark:bg-[#0e1015]',
          isDragging
            ? 'border-red-500 ring-2 ring-red-500/25 shadow-[0_18px_40px_-14px_rgba(225,29,72,0.3)] dark:border-rose-500'
            : isReady
              ? 'border-emerald-500/40 dark:border-emerald-500/30'
              : isError
                ? 'border-red-400/70 dark:border-red-500/45'
                : 'border-zinc-200/90 hover:border-red-500/35 dark:border-zinc-800/90 dark:hover:border-red-500/40'
        )}
      >
        {/* Subtle top edge illumination */}
        <div
          aria-hidden="true"
          className={cn(
            'pointer-events-none absolute inset-x-8 top-0 h-px transition-opacity duration-300',
            isDragging
              ? 'bg-gradient-to-r from-transparent via-red-500 to-transparent opacity-100'
              : 'bg-gradient-to-r from-transparent via-red-500/50 to-transparent opacity-0 group-hover/tilt:opacity-100'
          )}
        />

        <div className="mb-4 flex items-center justify-between gap-3">
          <div>
            <span className="font-mono text-[11px] font-semibold uppercase tracking-widest text-red-600 dark:text-rose-400">
              {slotLabel}
            </span>
            <h3 className="mt-0.5 font-display text-base font-semibold text-zinc-950 dark:text-zinc-100">
              {periodTitle}
            </h3>
          </div>
          <Badge
            tone={
              isReady
                ? 'emerald'
                : isError
                  ? 'rose'
                  : isUploading
                    ? 'amber'
                    : 'neutral'
            }
          >
            {isReady
              ? `Uploaded · ${summary.sheet_count} sheet${summary.sheet_count === 1 ? '' : 's'}`
              : isError
                ? 'Upload Failed'
                : isUploading
                  ? progress >= 100
                    ? 'Inspecting...'
                    : `Uploading ${progress}%`
                  : '.xlsx / .xls'}
          </Badge>
        </div>

        <input
          ref={inputRef}
          type="file"
          accept=".xlsx,.xls,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet,application/vnd.ms-excel"
          onChange={handleInputChange}
          className="sr-only"
          aria-label={`Browse file for ${slotLabel}`}
        />

        {isIdle ? (
          <div
            role="button"
            tabIndex={0}
            onClick={openFileBrowser}
            onKeyDown={(e) => {
              if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault();
                openFileBrowser();
              }
            }}
            onDrop={handleDrop}
            onDragOver={handleDragOver}
            onDragLeave={handleDragLeave}
            className={cn(
              'group flex cursor-pointer flex-col items-center justify-center rounded-xl border border-dashed px-6 py-10 text-center transition-all duration-200',
              isDragging
                ? 'scale-[0.99] border-red-500 bg-red-50/80 dark:border-rose-500 dark:bg-red-500/12'
                : 'border-zinc-300 bg-zinc-50/80 hover:border-red-400/80 hover:bg-zinc-100/70 dark:border-zinc-700/80 dark:bg-zinc-950/60 dark:hover:border-rose-500/50 dark:hover:bg-zinc-900/90'
            )}
          >
            <div className="mb-3.5 flex h-12 w-12 items-center justify-center rounded-2xl border border-zinc-200/80 bg-white text-red-600 shadow-xs transition-transform duration-200 group-hover:scale-105 group-hover:-translate-y-0.5 dark:border-zinc-800 dark:bg-zinc-900 dark:text-rose-400">
              <UploadCloud className="h-5 w-5" />
            </div>
            <p className="text-sm font-medium text-zinc-900 dark:text-zinc-100">
              {isDragging
                ? 'Drop Excel workbook to upload'
                : 'Drag & drop Excel workbook here'}
            </p>
            <p className="mt-1 text-xs text-zinc-500 dark:text-zinc-400">
              {exampleHint} · Max {maxSizeMb} MB
            </p>
            <div className="mt-5">
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={(e) => {
                  e.stopPropagation();
                  openFileBrowser();
                }}
                icon={<FolderOpen className="h-3.5 w-3.5" />}
              >
                Browse Files
              </Button>
            </div>
          </div>
        ) : (
          <div
            onDrop={handleDrop}
            onDragOver={handleDragOver}
            onDragLeave={handleDragLeave}
            className={cn(
              'rounded-xl border p-5 transition-all duration-200',
              isReady
                ? 'border-zinc-200 bg-zinc-50/90 dark:border-zinc-800 dark:bg-zinc-950/70'
                : isError
                  ? 'border-red-300 bg-red-50/60 dark:border-red-500/40 dark:bg-red-500/10'
                  : 'border-amber-200 bg-amber-50/50 dark:border-amber-500/30 dark:bg-amber-500/10',
              isDragging && 'ring-2 ring-red-500/35'
            )}
          >
            <div className="flex items-start justify-between gap-3">
              <div className="flex min-w-0 items-start gap-3">
                <div
                  className={cn(
                    'flex h-10 w-10 shrink-0 items-center justify-center rounded-xl',
                    isReady
                      ? 'bg-emerald-50 text-emerald-600 dark:bg-emerald-500/12 dark:text-emerald-400'
                      : isError
                        ? 'bg-red-100 text-red-700 dark:bg-red-500/20 dark:text-red-300'
                        : 'bg-amber-100 text-amber-700 dark:bg-amber-500/20 dark:text-amber-300'
                  )}
                >
                  {isUploading ? (
                    <Loader2 className="h-5 w-5 animate-spin" />
                  ) : (
                    <FileSpreadsheet className="h-5 w-5" />
                  )}
                </div>

                <div className="min-w-0 flex-1">
                  <p
                    className="truncate text-sm font-semibold text-zinc-950 dark:text-zinc-100"
                    title={summary?.original_filename ?? filename ?? ''}
                  >
                    {summary?.original_filename ?? filename ?? 'Workbook'}
                  </p>

                  <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-zinc-500 dark:text-zinc-400">
                    {(summary?.size_bytes ?? sizeBytes) !== null && (
                      <span className="font-mono">
                        {formatFileSize((summary?.size_bytes ?? sizeBytes) as number)}
                      </span>
                    )}

                    {isReady && summary && (
                      <>
                        <span className="inline-flex items-center gap-1 font-medium text-emerald-700 dark:text-emerald-400">
                          <CheckCircle2 className="h-3.5 w-3.5" />
                          Ready ({summary.extension}) ·{' '}
                          {(
                            summary.sheets.find((s) => s.name === (selectedSheet || summary.selected_sheet))
                              ?.row_count ??
                            summary.sheets[0]?.row_count ??
                            0
                          ).toLocaleString()}{' '}
                          rows
                        </span>
                        <span className="inline-flex items-center gap-1 text-zinc-500 dark:text-zinc-400">
                          <Layers className="h-3.5 w-3.5" />
                          {summary.sheet_count} sheet{summary.sheet_count === 1 ? '' : 's'}
                        </span>
                      </>
                    )}

                    {isUploading && (
                      <span className="font-medium text-amber-700 dark:text-amber-300">
                        {progress >= 100
                          ? 'Validating magic bytes & inspecting worksheets...'
                          : `Uploading workbook (${progress}%)...`}
                      </span>
                    )}

                    {isError && (
                      <span className="inline-flex items-start gap-1 font-medium text-red-600 dark:text-red-400">
                        <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                        <span>{errorMessage || 'Workbook failed validation.'}</span>
                      </span>
                    )}
                  </div>
                </div>
              </div>
            </div>

            {isUploading && (
              <div className="mt-4 h-1.5 w-full overflow-hidden rounded-full bg-zinc-200 dark:bg-zinc-800">
                <div
                  className="h-full rounded-full bg-gradient-to-r from-red-500 to-rose-500 transition-all duration-200"
                  style={{ width: `${Math.max(8, progress)}%` }}
                />
              </div>
            )}

            {isReady && summary.sheets.length > 1 && onSheetChange && (
              <div className="mt-3 flex items-center gap-2 text-xs">
                <label
                  htmlFor={`sheet-${slotLabel}`}
                  className="font-medium text-zinc-600 dark:text-zinc-400"
                >
                  Sheet:
                </label>
                <select
                  id={`sheet-${slotLabel}`}
                  value={selectedSheet || summary.selected_sheet || summary.sheets[0].name}
                  onChange={(e) => onSheetChange(e.target.value)}
                  className="h-8 rounded-lg border border-zinc-200 bg-white px-2.5 text-xs font-medium text-zinc-900 focus:border-red-500 focus:outline-none dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-100"
                >
                  {summary.sheets.map((s) => (
                    <option key={s.name} value={s.name}>
                      {s.name} ({s.row_count.toLocaleString()} rows)
                    </option>
                  ))}
                </select>
              </div>
            )}

            {isReady && summary.warnings.length > 0 && (
              <div className="mt-3 flex items-start gap-2 rounded-lg border border-amber-200/80 bg-amber-50/70 px-3 py-2 text-xs text-amber-800 dark:border-amber-500/25 dark:bg-amber-500/10 dark:text-amber-300">
                <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-600 dark:text-amber-400" />
                <div className="space-y-0.5">
                  {summary.warnings.map((warn) => (
                    <p key={warn}>{warn}</p>
                  ))}
                </div>
              </div>
            )}

            {!isUploading && (
              <div className="mt-4 flex flex-wrap items-center justify-end gap-2 border-t border-zinc-200/70 pt-3.5 dark:border-zinc-800/80">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={openFileBrowser}
                  icon={<RefreshCw className="h-3.5 w-3.5" />}
                >
                  Replace
                </Button>
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={onRemoveFile}
                  icon={<Trash2 className="h-3.5 w-3.5 text-red-500" />}
                  className="text-red-600 hover:bg-red-50 hover:text-red-700 dark:text-rose-400 dark:hover:bg-red-500/10"
                >
                  Remove
                </Button>
              </div>
            )}
          </div>
        )}
      </div>
    </TiltSurface>
  );
}
