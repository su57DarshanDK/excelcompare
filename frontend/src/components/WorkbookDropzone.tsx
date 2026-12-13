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
          'relative overflow-hidden rounded-2xl border bg-[#FFFFFF] p-6 surface-elevated transition-all duration-200 dark:bg-[#2E3539]/94',
          isDragging
            ? 'border-[#60796A] ring-2 ring-[#A8BBAE]/45 shadow-[0_18px_40px_-14px_rgba(96,121,106,0.28)] dark:border-[#A8BBAE] dark:shadow-[0_18px_40px_-14px_rgba(168,187,174,0.28)]'
            : isReady
              ? 'border-[#A8BBAE] dark:border-[#A8BBAE]/60'
              : isError
                ? 'border-2 border-[#303638] dark:border-[#D9DDE0]'
                : 'border-[#D9DDE0] hover:border-[#89939A] dark:border-[#D9DDE0]/24 dark:hover:border-[#A8BBAE]/60'
        )}
      >
        {/* Subtle Champagne & Sage top edge illumination */}
        <div
          aria-hidden="true"
          className={cn(
            'pointer-events-none absolute inset-x-8 top-0 h-px transition-opacity duration-300',
            isDragging
              ? 'bg-gradient-to-r from-transparent via-[#A8BBAE] to-transparent opacity-100'
              : 'bg-gradient-to-r from-transparent via-[#C6AD83]/65 to-transparent opacity-0 group-hover/tilt:opacity-100'
          )}
        />

        <div className="mb-4 flex items-center justify-between gap-3">
          <div>
            <span className="font-mono text-[11px] font-semibold uppercase tracking-widest text-[#60796A] dark:text-[#A8BBAE]">
              {slotLabel}
            </span>
            <h3 className="mt-0.5 font-display text-base font-semibold text-[#171B1D] dark:text-[#F0EEE8]">
              {periodTitle}
            </h3>
          </div>
          <Badge
            tone={
              isReady
                ? 'sage'
                : isError
                  ? 'graphite'
                  : isUploading
                    ? 'champagne'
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
                ? 'scale-[0.99] border-[#60796A] bg-[#E6ECE7]/75 dark:border-[#A8BBAE] dark:bg-[#333A3E]/90'
                : 'border-[#89939A]/65 bg-[#FAF9F5] hover:border-[#60796A] hover:bg-[#F0EEE8] dark:border-[#D9DDE0]/28 dark:bg-[#1E2326]/82 dark:hover:border-[#A8BBAE]/75 dark:hover:bg-[#333A3E]/75'
            )}
          >
            <div className="mb-3.5 flex h-12 w-12 items-center justify-center rounded-2xl border border-[#D9DDE0] bg-[#FFFFFF] text-[#60796A] shadow-xs transition-transform duration-200 group-hover:scale-105 group-hover:-translate-y-0.5 dark:border-[#D9DDE0]/24 dark:bg-[#333A3E] dark:text-[#B8CBBE]">
              <UploadCloud className="h-5 w-5" />
            </div>
            <p className="text-sm font-medium text-[#171B1D] dark:text-[#F0EEE8]">
              {isDragging
                ? 'Drop Excel workbook to upload'
                : 'Drag & drop Excel workbook here'}
            </p>
            <p className="mt-1 text-xs text-[#5E676E] dark:text-[#B4BDC3]">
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
                ? 'border-[#D9DDE0] bg-[#FAF9F5] dark:border-[#89939A]/30 dark:bg-[#171B1D]/78'
                : isError
                  ? 'border-2 border-[#303638] bg-[#F0EEE8] dark:border-[#D9DDE0] dark:bg-[#171B1D]/90'
                  : 'border-dashed border-[#C6AD83] bg-[#FAF8F3] dark:border-[#C6AD83]/50 dark:bg-[#171B1D]/80',
              isDragging && 'ring-2 ring-[#A8BBAE]/45'
            )}
          >
            <div className="flex items-start justify-between gap-3">
              <div className="flex min-w-0 items-start gap-3">
                <div
                  className={cn(
                    'flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border',
                    isReady
                      ? 'border-[#A8BBAE] bg-[#E6ECE7] text-[#35463C] dark:border-[#A8BBAE]/45 dark:bg-[#60796A]/25 dark:text-[#A8BBAE]'
                      : isError
                        ? 'border-[#303638] bg-[#303638] text-[#F0EEE8] dark:border-[#D9DDE0] dark:bg-[#F0EEE8] dark:text-[#171B1D]'
                        : 'border-[#C6AD83]/60 bg-[#FAF8F3] text-[#5B4B30] dark:border-[#C6AD83]/40 dark:bg-[#303638] dark:text-[#C6AD83]'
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
                    className="truncate text-sm font-semibold text-[#171B1D] dark:text-[#F0EEE8]"
                    title={summary?.original_filename ?? filename ?? ''}
                  >
                    {summary?.original_filename ?? filename ?? 'Workbook'}
                  </p>

                  <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-[#5E676E] dark:text-[#B4BDC3]">
                    {(summary?.size_bytes ?? sizeBytes) !== null && (
                      <span className="font-mono">
                        {formatFileSize((summary?.size_bytes ?? sizeBytes) as number)}
                      </span>
                    )}

                    {isReady && summary && (
                      <>
                        <span className="inline-flex items-center gap-1 font-semibold text-[#60796A] dark:text-[#A8BBAE]">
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
                        <span className="inline-flex items-center gap-1 text-[#5E676E] dark:text-[#B4BDC3]">
                          <Layers className="h-3.5 w-3.5" />
                          {summary.sheet_count} sheet{summary.sheet_count === 1 ? '' : 's'}
                        </span>
                      </>
                    )}

                    {isUploading && (
                      <span className="font-medium text-[#303638] dark:text-[#D9DDE0]">
                        {progress >= 100
                          ? 'Validating magic bytes & inspecting worksheets...'
                          : `Uploading workbook (${progress}%)...`}
                      </span>
                    )}

                    {isError && (
                      <span className="inline-flex items-start gap-1 font-semibold text-[#171B1D] dark:text-[#F0EEE8]">
                        <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                        <span>{errorMessage || 'Workbook failed validation.'}</span>
                      </span>
                    )}
                  </div>
                </div>
              </div>
            </div>

            {isUploading && (
              <div className="mt-4 h-1.5 w-full overflow-hidden rounded-full bg-[#D9DDE0] dark:bg-[#303638]">
                <div
                  className="h-full rounded-full bg-gradient-to-r from-[#60796A] via-[#A8BBAE] to-[#C6AD83] transition-all duration-200"
                  style={{ width: `${Math.max(8, progress)}%` }}
                />
              </div>
            )}

            {isReady && summary.sheets.length > 1 && onSheetChange && (
              <div className="mt-3 flex items-center gap-2 text-xs">
                <label
                  htmlFor={`sheet-${slotLabel}`}
                  className="font-medium text-[#89939A]"
                >
                  Sheet:
                </label>
                <select
                  id={`sheet-${slotLabel}`}
                  value={selectedSheet || summary.selected_sheet || summary.sheets[0].name}
                  onChange={(e) => onSheetChange(e.target.value)}
                  className="h-8 rounded-lg border border-[#D9DDE0] bg-[#FFFFFF] px-2.5 text-xs font-medium text-[#171B1D] focus:border-[#60796A] focus:outline-none dark:border-[#89939A]/40 dark:bg-[#303638] dark:text-[#F0EEE8] dark:focus:border-[#A8BBAE]"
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
              <div className="mt-3 flex items-start gap-2 rounded-lg border border-dashed border-[#C6AD83] bg-[#FAF8F3] px-3 py-2 text-xs text-[#303638] dark:border-[#C6AD83]/50 dark:bg-[#303638]/75 dark:text-[#E2D2B5]">
                <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#8C744E] dark:text-[#C6AD83]" />
                <div className="space-y-0.5">
                  {summary.warnings.map((warn) => (
                    <p key={warn}>{warn}</p>
                  ))}
                </div>
              </div>
            )}

            {!isUploading && (
              <div className="mt-4 flex flex-wrap items-center justify-end gap-2 border-t border-[#D9DDE0]/80 pt-3.5 dark:border-[#89939A]/25">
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
                  icon={<Trash2 className="h-3.5 w-3.5 text-[#89939A]" />}
                  className="text-[#303638] hover:bg-[#E7E4DD] hover:text-[#171B1D] dark:text-[#D9DDE0] dark:hover:bg-[#303638]"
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
