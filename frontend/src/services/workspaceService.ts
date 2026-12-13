import {
  apiDelete,
  apiDownloadBlob,
  apiGet,
  apiPost,
  apiUploadWithProgress,
} from './apiClient';
import type {
  ClassificationFilter,
  ComparisonRecord,
  ComparisonSummaryResponse,
  ConfigurationValidationResponse,
  FieldComparisonRules,
  MappingSuggestionsResponse,
  PaginatedComparisonResultsResponse,
  PrintReportDataResponse,
  SheetsListResponse,
  StagedWorkbookSummary,
  WorkbookDeleteResponse,
  WorkbookSlot,
  WorkspaceConfigurationRequest,
  WorkspaceCreateResponse,
  WorkspaceWorkbooksResponse,
  WorksheetPreviewResponse,
} from '../types/api';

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

export function downloadComparisonXlsx(
  workspaceId: string,
  comparisonId: string,
  classification: ClassificationFilter = 'ALL'
): Promise<{ blob: Blob; filename: string }> {
  const qs = `?classification=${encodeURIComponent(classification)}`;
  return apiDownloadBlob(
    `/workspaces/${encodeURIComponent(workspaceId)}/comparisons/${encodeURIComponent(comparisonId)}/export/xlsx${qs}`,
    `excelcompare_${comparisonId}_${classification.toLowerCase()}.xlsx`
  );
}

export function downloadComparisonPdf(
  workspaceId: string,
  comparisonId: string,
  classification: ClassificationFilter = 'ALL'
): Promise<{ blob: Blob; filename: string }> {
  const qs = `?classification=${encodeURIComponent(classification)}`;
  return apiDownloadBlob(
    `/workspaces/${encodeURIComponent(workspaceId)}/comparisons/${encodeURIComponent(comparisonId)}/export/pdf${qs}`,
    `excelcompare_${comparisonId}_${classification.toLowerCase()}.pdf`
  );
}

export function getPrintReportData(
  workspaceId: string,
  comparisonId: string,
  classification: ClassificationFilter = 'ALL'
): Promise<PrintReportDataResponse> {
  const qs = `?classification=${encodeURIComponent(classification)}`;
  return apiGet<PrintReportDataResponse>(
    `/workspaces/${encodeURIComponent(workspaceId)}/comparisons/${encodeURIComponent(comparisonId)}/export/print-data${qs}`
  );
}
