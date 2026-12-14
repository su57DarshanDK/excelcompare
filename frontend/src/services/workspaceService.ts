import {
  apiDelete,
  apiDownloadBlob,
  apiDownloadBlobPost,
  apiGet,
  apiPost,
  apiUploadWithProgress,
} from './apiClient';
import type {
  AutoCompareRequest,
  AutoCompareResponse,
  ClassificationFilter,
  ColumnMutationResponse,
  ComparisonRecord,
  ComparisonSummaryResponse,
  ConfigurationValidationResponse,
  FieldComparisonRules,
  MappingSuggestionsResponse,
  PaginatedComparisonResultsResponse,
  PrintReportDataResponse,
  ResultMutationResponse,
  SheetsListResponse,
  StagedWorkbookSummary,
  StatelessCompareResponse,
  StatelessExportRequest,
  WorkbookDeleteResponse,
  WorkbookSlot,
  WorkspaceConfigurationRequest,
  WorkspaceCreateResponse,
  WorkspaceWorkbooksResponse,
  WorksheetPreviewResponse,
} from '../types/api';

export function inspectWorkbookStateless(
  slot: WorkbookSlot,
  file: File,
  onProgress?: (percent: number) => void
): Promise<StagedWorkbookSummary> {
  const formData = new FormData();
  formData.append('slot', slot);
  formData.append('file', file);
  return apiUploadWithProgress<StagedWorkbookSummary>(
    '/stateless/inspect',
    formData,
    onProgress
  );
}

export function autoCompareStateless(params: {
  fileA: File;
  fileB: File;
  fileASheet?: string | null;
  fileBSheet?: string | null;
  identifierColumn?: string | null;
}): Promise<StatelessCompareResponse> {
  const formData = new FormData();
  formData.append('file_a', params.fileA);
  formData.append('file_b', params.fileB);
  if (params.fileASheet) formData.append('file_a_sheet', params.fileASheet);
  if (params.fileBSheet) formData.append('file_b_sheet', params.fileBSheet);
  if (params.identifierColumn) formData.append('identifier_column', params.identifierColumn);
  return apiUploadWithProgress<StatelessCompareResponse>('/stateless/compare', formData);
}

export function exportStatelessXlsx(
  payload: StatelessExportRequest
): Promise<{ blob: Blob; filename: string }> {
  return apiDownloadBlobPost(
    '/stateless/export/xlsx',
    payload,
    `excelcompare_missing_${payload.comparison_id}.xlsx`
  );
}

export function exportStatelessPdf(
  payload: StatelessExportRequest
): Promise<{ blob: Blob; filename: string }> {
  return apiDownloadBlobPost(
    '/stateless/export/pdf',
    payload,
    `excelcompare_missing_${payload.comparison_id}.pdf`
  );
}

export function createWorkspace(): Promise<WorkspaceCreateResponse> {
  return apiPost<WorkspaceCreateResponse>('/workspaces');
}

export function uploadWorkbookToWorkspace(
  workspaceId: string,
  slot: WorkbookSlot,
  file: File,
  onProgress?: (percent: number) => void
): Promise<StagedWorkbookSummary> {
  const formData = new FormData();
  formData.append('slot', slot);
  formData.append('file', file);
  return apiUploadWithProgress<StagedWorkbookSummary>(
    `/workspaces/${encodeURIComponent(workspaceId)}/workbooks`,
    formData,
    onProgress
  );
}

export function getWorkspaceWorkbooks(
  workspaceId: string
): Promise<WorkspaceWorkbooksResponse> {
  return apiGet<WorkspaceWorkbooksResponse>(
    `/workspaces/${encodeURIComponent(workspaceId)}/workbooks`
  );
}

export function getWorkbookSheets(
  workspaceId: string,
  workbookId: string
): Promise<SheetsListResponse> {
  return apiGet<SheetsListResponse>(
    `/workspaces/${encodeURIComponent(workspaceId)}/workbooks/${encodeURIComponent(workbookId)}/sheets`
  );
}

export function getWorkbookPreview(
  workspaceId: string,
  workbookId: string,
  params: {
    sheetName?: string;
    page?: number;
    pageSize?: number;
    search?: string;
  } = {}
): Promise<WorksheetPreviewResponse> {
  const searchParams = new URLSearchParams();
  if (params.sheetName) searchParams.set('sheet_name', params.sheetName);
  if (params.page) searchParams.set('page', String(params.page));
  if (params.pageSize) searchParams.set('page_size', String(params.pageSize));
  if (params.search && params.search.trim()) searchParams.set('search', params.search.trim());

  const query = searchParams.toString();
  const suffix = query ? `?${query}` : '';
  return apiGet<WorksheetPreviewResponse>(
    `/workspaces/${encodeURIComponent(workspaceId)}/workbooks/${encodeURIComponent(workbookId)}/preview${suffix}`
  );
}

export function getMappingSuggestions(
  workspaceId: string,
  sheetA?: string,
  sheetB?: string
): Promise<MappingSuggestionsResponse> {
  const searchParams = new URLSearchParams();
  if (sheetA) searchParams.set('sheet_a', sheetA);
  if (sheetB) searchParams.set('sheet_b', sheetB);
  const query = searchParams.toString();
  const suffix = query ? `?${query}` : '';
  return apiGet<MappingSuggestionsResponse>(
    `/workspaces/${encodeURIComponent(workspaceId)}/mapping-suggestions${suffix}`
  );
}

export function saveWorkspaceConfiguration(
  workspaceId: string,
  payload: WorkspaceConfigurationRequest
): Promise<ConfigurationValidationResponse> {
  return apiPost<ConfigurationValidationResponse>(
    `/workspaces/${encodeURIComponent(workspaceId)}/configuration`,
    payload
  );
}

export function deleteWorkbookFromWorkspace(
  workspaceId: string,
  workbookId: string
): Promise<WorkbookDeleteResponse> {
  return apiDelete<WorkbookDeleteResponse>(
    `/workspaces/${encodeURIComponent(workspaceId)}/workbooks/${encodeURIComponent(workbookId)}`
  );
}

export function executeComparison(
  workspaceId: string,
  fieldRules?: FieldComparisonRules
): Promise<ComparisonSummaryResponse> {
  return apiPost<ComparisonSummaryResponse>(
    `/workspaces/${encodeURIComponent(workspaceId)}/compare`,
    fieldRules ? { field_rules: fieldRules } : {}
  );
}

export function getComparisonSummary(
  workspaceId: string,
  comparisonId: string
): Promise<ComparisonSummaryResponse> {
  return apiGet<ComparisonSummaryResponse>(
    `/workspaces/${encodeURIComponent(workspaceId)}/comparisons/${encodeURIComponent(comparisonId)}`
  );
}

export function getComparisonResults(
  workspaceId: string,
  comparisonId: string,
  params: {
    classification?: ClassificationFilter;
    duplicateOnly?: boolean;
    search?: string;
    sortBy?: string;
    sortDir?: 'asc' | 'desc';
    page?: number;
    pageSize?: number;
  } = {}
): Promise<PaginatedComparisonResultsResponse> {
  const searchParams = new URLSearchParams();
  if (params.classification && params.classification !== 'ALL') {
    searchParams.set('classification', params.classification);
  }
  if (params.duplicateOnly) {
    searchParams.set('duplicate_only', 'true');
  }
  if (params.search && params.search.trim()) {
    searchParams.set('search', params.search.trim());
  }
  if (params.sortBy) {
    searchParams.set('sort_by', params.sortBy);
  }
  if (params.sortDir) {
    searchParams.set('sort_dir', params.sortDir);
  }
  if (params.page) searchParams.set('page', String(params.page));
  if (params.pageSize) searchParams.set('page_size', String(params.pageSize));

  const query = searchParams.toString();
  const suffix = query ? `?${query}` : '';
  return apiGet<PaginatedComparisonResultsResponse>(
    `/workspaces/${encodeURIComponent(workspaceId)}/comparisons/${encodeURIComponent(comparisonId)}/results${suffix}`
  );
}

export function getComparisonResultDetail(
  workspaceId: string,
  comparisonId: string,
  resultId: string
): Promise<ComparisonRecord> {
  return apiGet<ComparisonRecord>(
    `/workspaces/${encodeURIComponent(workspaceId)}/comparisons/${encodeURIComponent(comparisonId)}/results/${encodeURIComponent(resultId)}`
  );
}

function buildExportQuery(params: {
  classification?: ClassificationFilter;
  search?: string;
  sortBy?: string;
  sortDir?: 'asc' | 'desc';
}): string {
  const qs = new URLSearchParams();
  qs.set('classification', params.classification ?? 'MISSING');
  if (params.search && params.search.trim()) qs.set('search', params.search.trim());
  if (params.sortBy) qs.set('sort_by', params.sortBy);
  if (params.sortDir) qs.set('sort_dir', params.sortDir);
  return `?${qs.toString()}`;
}

export function downloadComparisonXlsx(
  workspaceId: string,
  comparisonId: string,
  params: {
    classification?: ClassificationFilter;
    search?: string;
    sortBy?: string;
    sortDir?: 'asc' | 'desc';
  } = {}
): Promise<{ blob: Blob; filename: string }> {
  const qs = buildExportQuery(params);
  return apiDownloadBlob(
    `/workspaces/${encodeURIComponent(workspaceId)}/comparisons/${encodeURIComponent(comparisonId)}/export/xlsx${qs}`,
    `excelcompare_missing_${comparisonId}.xlsx`
  );
}

export function downloadComparisonPdf(
  workspaceId: string,
  comparisonId: string,
  params: {
    classification?: ClassificationFilter;
    search?: string;
    sortBy?: string;
    sortDir?: 'asc' | 'desc';
  } = {}
): Promise<{ blob: Blob; filename: string }> {
  const qs = buildExportQuery(params);
  return apiDownloadBlob(
    `/workspaces/${encodeURIComponent(workspaceId)}/comparisons/${encodeURIComponent(comparisonId)}/export/pdf${qs}`,
    `excelcompare_missing_${comparisonId}.pdf`
  );
}

export function getPrintReportData(
  workspaceId: string,
  comparisonId: string,
  params: {
    classification?: ClassificationFilter;
    search?: string;
    sortBy?: string;
    sortDir?: 'asc' | 'desc';
  } = {}
): Promise<PrintReportDataResponse> {
  const qs = buildExportQuery(params);
  return apiGet<PrintReportDataResponse>(
    `/workspaces/${encodeURIComponent(workspaceId)}/comparisons/${encodeURIComponent(comparisonId)}/export/print-data${qs}`
  );
}

export function deleteComparisonColumn(
  workspaceId: string,
  comparisonId: string,
  columnName: string
): Promise<ColumnMutationResponse> {
  return apiDelete<ColumnMutationResponse>(
    `/workspaces/${encodeURIComponent(workspaceId)}/comparisons/${encodeURIComponent(comparisonId)}/columns?column_name=${encodeURIComponent(columnName)}`
  );
}

export function restoreComparisonColumn(
  workspaceId: string,
  comparisonId: string,
  columnName: string
): Promise<ColumnMutationResponse> {
  return apiPost<ColumnMutationResponse>(
    `/workspaces/${encodeURIComponent(workspaceId)}/comparisons/${encodeURIComponent(comparisonId)}/columns/restore?column_name=${encodeURIComponent(columnName)}`
  );
}

export function autoCompareWorkbooks(
  workspaceId: string,
  payload: AutoCompareRequest = {}
): Promise<AutoCompareResponse> {
  return apiPost<AutoCompareResponse>(
    `/workspaces/${encodeURIComponent(workspaceId)}/auto-compare`,
    payload
  );
}

export function deleteComparisonResultRow(
  workspaceId: string,
  comparisonId: string,
  resultId: string
): Promise<ResultMutationResponse> {
  return apiDelete<ResultMutationResponse>(
    `/workspaces/${encodeURIComponent(workspaceId)}/comparisons/${encodeURIComponent(comparisonId)}/results/${encodeURIComponent(resultId)}`
  );
}

export function restoreComparisonResultRow(
  workspaceId: string,
  comparisonId: string,
  resultId: string
): Promise<ResultMutationResponse> {
  return apiPost<ResultMutationResponse>(
    `/workspaces/${encodeURIComponent(workspaceId)}/comparisons/${encodeURIComponent(comparisonId)}/results/${encodeURIComponent(resultId)}/restore`
  );
}
