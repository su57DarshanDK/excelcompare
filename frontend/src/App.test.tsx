import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { AppRoutes } from './App';
import { fetchHealthStatus } from './services/healthService';

class ResizeObserverStub {
  observe() {}
  unobserve() {}
  disconnect() {}
}

globalThis.ResizeObserver = ResizeObserverStub;

const mockHealthPayload = {
  status: 'ok',
  service: 'EXCELCOMPARE',
  version: '0.1.0',
  environment: 'development',
  phase: 'Phase 1 - Foundation',
  timestamp: '2026-12-13T18:00:00Z',
  database: { status: 'connected', engine: 'sqlite' },
  upload_policy: {
    max_upload_size_mb: 25,
    allowed_extensions: ['.xls', '.xlsx'],
    source_files_immutable: true,
    auto_cleanup_enabled: true,
  },
};

const {
  mockWorkbookA,
  mockWorkbookB,
  mockPreviewA,
  mockSuggestions,
  mockComparisonSummary,
  mockComparisonResults,
  mockPrintReportData,
} = vi.hoisted(() => {
  const wbA = {
    workbook_id: 'wb_aaaa1111bbbb2222',
    slot: 'file_a' as const,
    original_filename: 'November_2026.xlsx',
    extension: '.xlsx',
    size_bytes: 2048,
    sha256_digest: 'a'.repeat(64),
    uploaded_at: '2026-12-13T18:01:00Z',
    sheet_count: 2,
    selected_sheet: 'Vehicles',
    warnings: [],
    sheets: [
      {
        name: 'Vehicles',
        row_count: 2,
        column_count: 3,
        header_row_number: 1,
        is_empty: false,
        has_missing_headers: false,
        has_duplicate_headers: false,
        duplicate_header_names: [],
        has_merged_headers: false,
        warnings: [],
        headers: [
          { key: 'RC Number', name: 'RC Number', normalized_name: 'rc number', index: 0, is_duplicate: false, is_missing_header: false },
          { key: 'Chassis Number', name: 'Chassis Number', normalized_name: 'chassis number', index: 1, is_duplicate: false, is_missing_header: false },
          { key: 'Owner Name', name: 'Owner Name', normalized_name: 'owner name', index: 2, is_duplicate: false, is_missing_header: false },
        ],
      },
      {
        name: 'Summary',
        row_count: 0,
        column_count: 0,
        header_row_number: null,
        is_empty: true,
        has_missing_headers: false,
        has_duplicate_headers: false,
        duplicate_header_names: [],
        has_merged_headers: false,
        warnings: ['Worksheet is empty.'],
        headers: [],
      },
    ],
  };

  const wbB = {
    ...wbA,
    workbook_id: 'wb_cccc3333dddd4444',
    slot: 'file_b' as const,
    original_filename: 'December_2026.xlsx',
    sheets: [
      {
        name: 'Vehicle Data',
        row_count: 2,
        column_count: 3,
        header_row_number: 1,
        is_empty: false,
        has_missing_headers: false,
        has_duplicate_headers: false,
        duplicate_header_names: [],
        has_merged_headers: false,
        warnings: [],
        headers: [
          { key: 'RC Number', name: 'RC Number', normalized_name: 'rc number', index: 0, is_duplicate: false, is_missing_header: false },
          { key: 'Chassis Number', name: 'Chassis Number', normalized_name: 'chassis number', index: 1, is_duplicate: false, is_missing_header: false },
          { key: 'Customer Name', name: 'Customer Name', normalized_name: 'customer name', index: 2, is_duplicate: false, is_missing_header: false },
        ],
      },
    ],
    sheet_count: 1,
    selected_sheet: 'Vehicle Data',
  };

  return {
    mockWorkbookA: wbA,
    mockWorkbookB: wbB,
    mockPreviewA: {
      workspace_id: 'ws_1111222233334444',
      workbook_id: 'wb_aaaa1111bbbb2222',
      slot: 'file_a' as const,
      sheet_name: 'Vehicles',
      page: 1,
      page_size: 50,
      total_records: 2,
      filtered_records: 2,
      total_pages: 1,
      total_columns: 3,
      columns: wbA.sheets[0].headers,
      rows: [
        {
          row_number: 2,
          cells: { 'RC Number': '001234', 'Chassis Number': 'CH01', 'Owner Name': 'Rahul' },
          empty_fields: [],
        },
        {
          row_number: 3,
          cells: { 'RC Number': 'KA02CD5678', 'Chassis Number': 'CH02', 'Owner Name': '' },
          empty_fields: ['Owner Name'],
        },
      ],
      warnings: [],
    },
    mockSuggestions: {
      workspace_id: 'ws_1111222233334444',
      sheet_a: 'Vehicles',
      sheet_b: 'Vehicle Data',
      suggestions: [
        {
          source_column: 'RC Number',
          target_column: 'RC Number',
          confidence: 'exact_normalized',
          requires_confirmation: false,
          reason: 'Exact header match',
        },
        {
          source_column: 'Chassis Number',
          target_column: 'Chassis Number',
          confidence: 'exact_normalized',
          requires_confirmation: false,
          reason: 'Exact header match',
        },
        {
          source_column: 'Owner Name',
          target_column: 'Customer Name',
          confidence: 'token_similarity',
          requires_confirmation: true,
          reason: 'Partial header similarity',
        },
      ],
      unmapped_source_columns: ['Owner Name'],
      unmapped_target_columns: ['Customer Name'],
    },
    mockComparisonSummary: {
      comparison_id: 'cmp_5555666677778888',
      workspace_id: 'ws_1111222233334444',
      status: 'completed',
      baseline_filename: 'November.xlsx',
      target_filename: 'December.xlsx',
      disabled_comparison_fields: [],
      summary: {
        total_file_a_records: 2,
        total_file_b_records: 2,
        matched_records: 1,
        changed_records: 1,
        missing_records: 0,
        new_records: 0,
        duplicate_groups: 1,
        duplicate_rows: 1,
        invalid_file_a_records: 0,
        invalid_file_b_records: 0,
      },
      configuration: {},
      field_rules: {
        trim_field_whitespace: true,
        case_sensitive_values: true,
        normalize_numeric_values: false,
        normalize_dates: true,
        treat_blank_and_null_equal: true,
      },
      diagnostics: {
        execution_time_ms: 4.2,
        records_per_second: 950.0,
        normalization_rules_applied: ['unicode_nfc', 'leading_zero_preservation'],
        pairing_strategy: 'Deterministic multiset matching',
        duplicate_pairing_fallback_groups: 0,
        warnings: [],
      },
      duplicate_groups: [
        {
          duplicate_group_id: 'dup_1234',
          normalized_key: '["001234","ch01"]',
          original_key_display: '001234 | CH01',
          file_a_count: 2,
          file_b_count: 1,
          file_a_rows: [2, 3],
          file_b_rows: [2],
          matched_pairs_count: 1,
          unmatched_file_a_count: 1,
          unmatched_file_b_count: 0,
          summary: 'Duplicated in File A -> 1 paired, 1 missing.',
        },
      ],
      created_at: '2026-12-13T18:03:00Z',
      algorithm_version: '3.0.0',
    },
    mockComparisonResults: {
      comparison_id: 'cmp_5555666677778888',
      workspace_id: 'ws_1111222233334444',
      page: 1,
      page_size: 50,
      total_items: 2,
      filtered_items: 2,
      total_pages: 1,
      items: [
        {
          result_id: 'res_changed_001',
          classification: 'CHANGED' as const,
          duplicate_flags: {
            is_duplicate: true,
            is_duplicate_in_file_a: true,
            is_duplicate_in_file_b: false,
            duplicate_group_id: 'dup_1234',
            file_a_occurrence_count: 2,
            file_b_occurrence_count: 1,
          },
          file_a_sheet: 'Vehicles',
          file_b_sheet: 'Vehicle Data',
          file_a_row: 2,
          file_b_row: 2,
          file_a_original: { 'RC Number': '001234', 'Chassis Number': 'CH01', 'Owner Name': 'Rahul' },
          file_b_original: { 'RC Number': '001234', 'Chassis Number': 'CH01', 'Customer Name': 'Rahul Kumar' },
          original_key: { 'RC Number': '001234', 'Chassis Number': 'CH01' },
          original_key_display: '001234 | CH01',
          normalized_key: '["001234","ch01"]',
          matching_relationship: 'many_to_one' as const,
          field_differences: [
            {
              field_name: 'Owner Name',
              target_field_name: 'Customer Name',
              previous_value: 'Rahul',
              current_value: 'Rahul Kumar',
              file_a_row: 2,
              file_b_row: 2,
              applied_rules: ['unicode_nfc', 'case_sensitive'],
            },
          ],
          reason: '1 field(s) changed: Owner Name.',
        },
      ],
    },
    mockPrintReportData: {
      title: 'EXCELCOMPARE Audit Report — November.xlsx vs December.xlsx',
      comparison_id: 'cmp_5555666677778888',
      workspace_id: 'ws_1111222233334444',
      generated_at: '2026-12-13T18:05:00Z',
      comparison_created_at: '2026-12-13T18:03:00Z',
      algorithm_version: '3.0.0',
      baseline_filename: 'November.xlsx',
      target_filename: 'December.xlsx',
      classification_filter: 'ALL' as const,
      summary: {
        total_file_a_records: 2,
        total_file_b_records: 2,
        matched_records: 1,
        changed_records: 1,
        missing_records: 0,
        new_records: 0,
        duplicate_groups: 1,
        duplicate_rows: 1,
        invalid_file_a_records: 0,
        invalid_file_b_records: 0,
      },
      configuration: {
        identifier_columns: ['RC Number', 'Chassis Number'],
        compared_fields: ['Owner Name'],
      },
      enabled_comparison_fields: ['Owner Name'],
      disabled_comparison_fields: ['ISSUED_DT'],
      field_rules: {
        trim_field_whitespace: true,
        case_sensitive_values: true,
        normalize_numeric_values: false,
        normalize_dates: true,
        treat_blank_and_null_equal: true,
      },
      diagnostics: {
        execution_time_ms: 4.2,
        records_per_second: 950.0,
        normalization_rules_applied: ['unicode_nfc', 'leading_zero_preservation'],
        pairing_strategy: 'Deterministic multiset matching',
        duplicate_pairing_fallback_groups: 0,
        warnings: [],
      },
      duplicate_groups: [],
      records: [
        {
          result_id: 'res_changed_001',
          classification: 'CHANGED' as const,
          duplicate_flags: {
            is_duplicate: false,
            is_duplicate_in_file_a: false,
            is_duplicate_in_file_b: false,
            duplicate_group_id: null,
            file_a_occurrence_count: 1,
            file_b_occurrence_count: 1,
          },
          file_a_sheet: 'Vehicles',
          file_b_sheet: 'Vehicle Data',
          file_a_row: 2,
          file_b_row: 2,
          file_a_original: { 'RC Number': '001234', 'Owner Name': 'Rahul' },
          file_b_original: { 'RC Number': '001234', 'Customer Name': 'Rahul Kumar' },
          original_key: { 'RC Number': '001234' },
          original_key_display: '001234 | CH01',
          normalized_key: '["001234","ch01"]',
          matching_relationship: 'one_to_one' as const,
          field_differences: [
            {
              field_name: 'Owner Name',
              target_field_name: 'Customer Name',
              previous_value: 'Rahul',
              current_value: 'Rahul Kumar',
              file_a_row: 2,
              file_b_row: 2,
              applied_rules: ['unicode_nfc', 'case_sensitive'],
            },
          ],
          reason: '1 field(s) changed: Owner Name.',
        },
      ],
      total_matching_records: 1,
      truncated: false,
    },
  };
});

vi.mock('./services/workspaceService', async (importOriginal) => {
  const actual = await importOriginal<typeof import('./services/workspaceService')>();
  return {
    ...actual,
    createWorkspace: vi.fn().mockResolvedValue({
      workspace_id: 'ws_1111222233334444',
      created_at: '2026-12-13T18:00:00Z',
      expires_at: '2026-12-13T18:15:00Z',
      ttl_seconds: 900,
    }),
    uploadWorkbookToWorkspace: vi.fn(async (_wsId, slot) =>
      slot === 'file_a' ? mockWorkbookA : mockWorkbookB
    ),
    getWorkbookPreview: vi.fn().mockResolvedValue(mockPreviewA),
    getMappingSuggestions: vi.fn().mockResolvedValue(mockSuggestions),
    saveWorkspaceConfiguration: vi.fn().mockResolvedValue({
      status: 'valid',
      workspace_id: 'ws_1111222233334444',
      saved_at: '2026-12-13T18:02:00Z',
      summary: {
        file_a_sheet: 'Vehicles',
        file_b_sheet: 'Vehicle Data',
        identifier_mode: 'composite',
        identifier_columns: ['RC Number', 'Chassis Number'],
        column_mappings: [],
        compared_fields: ['Owner Name'],
        case_sensitive_ids: false,
        trim_whitespace: true,
      },
      warnings: [],
      ready_for_comparison: true,
    }),
    deleteWorkbookFromWorkspace: vi.fn().mockResolvedValue({
      status: 'deleted',
      workspace_id: 'ws_1111222233334444',
      workbook_id: 'wb_aaaa1111bbbb2222',
      slot: 'file_a',
    }),
    executeComparison: vi.fn().mockResolvedValue(mockComparisonSummary),
    getComparisonSummary: vi.fn().mockResolvedValue(mockComparisonSummary),
    getComparisonResults: vi.fn().mockResolvedValue(mockComparisonResults),
    getComparisonResultDetail: vi.fn().mockResolvedValue(mockComparisonResults.items[0]),
    downloadComparisonXlsx: vi.fn().mockResolvedValue({
      blob: new Blob(['xlsx'], {
        type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
      }),
      filename: 'excelcompare_cmp_5555666677778888_all.xlsx',
    }),
    downloadComparisonPdf: vi.fn().mockResolvedValue({
      blob: new Blob(['%PDF-1.4'], { type: 'application/pdf' }),
      filename: 'excelcompare_cmp_5555666677778888_all.pdf',
    }),
    getPrintReportData: vi.fn().mockResolvedValue(mockPrintReportData),
  };
});

describe('EXCELCOMPARE Phase 2 Full Workflow', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    Object.defineProperty(window, 'matchMedia', {
      writable: true,
      value: vi.fn().mockImplementation((query: string) => ({
        matches: false,
        media: query,
        onchange: null,
        addListener: vi.fn(),
        removeListener: vi.fn(),
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
        dispatchEvent: vi.fn(),
      })),
    });

    const gradientStub = { addColorStop: vi.fn() };
    vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue({
      clearRect: vi.fn(),
      setTransform: vi.fn(),
      save: vi.fn(),
      restore: vi.fn(),
      beginPath: vi.fn(),
      moveTo: vi.fn(),
      lineTo: vi.fn(),
      stroke: vi.fn(),
      fillRect: vi.fn(),
      strokeRect: vi.fn(),
      createRadialGradient: vi.fn(() => gradientStub),
      arc: vi.fn(),
      fill: vi.fn(),
    } as unknown as CanvasRenderingContext2D);

    vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response(JSON.stringify(mockHealthPayload), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      })
    );
  });

  it('connects to /api/health and parses backend status', async () => {
    const result = await fetchHealthStatus();
    expect(result.data.status).toBe('ok');
    expect(result.data.database.engine).toBe('sqlite');
  });

  it('renders 3D landing page and transitions to dashboard on Start Comparing', async () => {
    render(
      <MemoryRouter initialEntries={['/']}>
        <AppRoutes />
      </MemoryRouter>
    );

    expect(screen.getByText('COMPARE SMARTER.')).toBeInTheDocument();
    expect(screen.getByText("FIND WHAT'S MISSING.")).toBeInTheDocument();

    const startButtons = screen.getAllByRole('button', { name: /Start Comparing/i });
    fireEvent.click(startButtons[0]);

    await waitFor(() => {
      expect(screen.getByText('No workbook comparisons yet')).toBeInTheDocument();
    });
  });

  it('completes all 7 steps: upload, sheet selection, preview, mapping, composite ID, fields, and validation', async () => {
    render(
      <MemoryRouter initialEntries={['/compare/new']}>
        <AppRoutes />
      </MemoryRouter>
    );

    // Step 1: Upload both workbooks
    const fileInputA = screen.getByLabelText('Browse file for NOVEMBER / FILE A');
    const fileInputB = screen.getByLabelText('Browse file for DECEMBER / FILE B');

    fireEvent.change(fileInputA, {
      target: { files: [new File(['PK\x03\x04a'], 'November_2026.xlsx')] },
    });
    fireEvent.change(fileInputB, {
      target: { files: [new File(['PK\x03\x04b'], 'December_2026.xlsx')] },
    });

    await waitFor(() => {
      expect(screen.getByText('November_2026.xlsx')).toBeInTheDocument();
      expect(screen.getByText('December_2026.xlsx')).toBeInTheDocument();
    });

    // Advance to Step 2: Select Worksheets
    fireEvent.click(screen.getByRole('button', { name: /Continue to Sheets/i }));
    expect(screen.getByLabelText('Worksheet', { selector: '#sheet-select-NOVEMBER\\ \\/\\ FILE\\ A' })).toBeInTheDocument();

    // Advance to Step 3: Preview Data
    fireEvent.click(screen.getByRole('button', { name: /Continue to Preview/i }));
    await waitFor(() => {
      expect(screen.getByText('001234')).toBeInTheDocument();
    });
    expect(screen.getByText('empty')).toBeInTheDocument();

    // Advance to Step 4: Map Columns
    fireEvent.click(screen.getByRole('button', { name: /Continue to Map/i }));
    await waitFor(() => {
      expect(screen.getByText(/Suggestions Requiring Manual Confirmation/i)).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole('button', { name: /Confirm Pair/i }));

    // Advance to Step 5: Configure Composite Identification
    fireEvent.click(screen.getByRole('button', { name: /Continue to Identify/i }));
    fireEvent.click(screen.getByRole('button', { name: /Composite-Key Identification/i }));
    fireEvent.click(screen.getByRole('button', { name: /^RC Number/i }));
    fireEvent.click(screen.getByRole('button', { name: /^Chassis Number/i }));

    // Advance to Step 6: Select Comparison Fields
    fireEvent.click(screen.getByRole('button', { name: /Continue to Fields/i }));
    fireEvent.click(screen.getByRole('button', { name: /^Owner Name/i }));

    // Advance to Step 7: Review, Validate & Execute Comparison
    fireEvent.click(screen.getByRole('button', { name: /Continue to Review/i }));
    fireEvent.click(screen.getByRole('button', { name: /Execute Comparison/i }));

    await waitFor(() => {
      expect(screen.getByText('Reconciliation Audit Results')).toBeInTheDocument();
    });
    expect(screen.getAllByText('001234 | CH01').length).toBeGreaterThanOrEqual(2);

    // Open Audit Drawer
    fireEvent.click(screen.getByRole('button', { name: /Audit/i }));
    await waitFor(() => {
      expect(screen.getByRole('dialog', { name: /Record Audit Trail/i })).toBeInTheDocument();
    });
    expect(screen.getAllByText('Rahul Kumar').length).toBeGreaterThanOrEqual(2);
  });

  it('supports removing an uploaded workbook and surfaces backend upload errors', async () => {
    const wsSvc = await import('./services/workspaceService');
    vi.mocked(wsSvc.uploadWorkbookToWorkspace).mockRejectedValueOnce(
      new Error('Workbook is password-protected.')
    );

    render(
      <MemoryRouter initialEntries={['/compare/new']}>
        <AppRoutes />
      </MemoryRouter>
    );

    const fileInputA = screen.getByLabelText('Browse file for NOVEMBER / FILE A');
    fireEvent.change(fileInputA, {
      target: { files: [new File(['bad'], 'locked.xlsx')] },
    });

    await waitFor(() => {
      expect(screen.getByText('Workbook is password-protected.')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Remove/i }));
    expect(screen.queryByText('Workbook is password-protected.')).not.toBeInTheDocument();
  });

  it('displays extension mismatch warning without failing valid workbook upload', async () => {
    const wsSvc = await import('./services/workspaceService');
    vi.mocked(wsSvc.uploadWorkbookToWorkspace).mockResolvedValueOnce({
      ...mockWorkbookA,
      original_filename: 'DailySaleRegister__23_.xls',
      extension: '.xlsx',
      declared_extension: '.xls',
      detected_format: '.xlsx',
      warnings: [
        "Extension mismatch detected: file uses '.xls', but actual content is an OpenXML (.xlsx) workbook. Processed safely using the .xlsx engine.",
      ],
    });

    render(
      <MemoryRouter initialEntries={['/compare/new']}>
        <AppRoutes />
      </MemoryRouter>
    );

    const fileInputA = screen.getByLabelText('Browse file for NOVEMBER / FILE A');
    fireEvent.change(fileInputA, {
      target: { files: [new File(['PK\x03\x04'], 'DailySaleRegister (23).xls')] },
    });

    await waitFor(() => {
      expect(screen.getByText(/Extension mismatch detected/i)).toBeInTheDocument();
    });
    expect(screen.getByText(/Uploaded · 2 sheets/i)).toBeInTheDocument();
  });

  it('supports Phase 4 Excel/PDF exports with scope filters and Saved Configuration Snapshot', async () => {
    const wsSvc = await import('./services/workspaceService');
    const createObjectUrlMock = vi.fn(() => 'blob:mock-report');
    const revokeObjectUrlMock = vi.fn();
    const clickSpy = vi
      .spyOn(HTMLAnchorElement.prototype, 'click')
      .mockImplementation(() => {});
    Object.defineProperty(URL, 'createObjectURL', {
      writable: true,
      value: createObjectUrlMock,
    });
    Object.defineProperty(URL, 'revokeObjectURL', {
      writable: true,
      value: revokeObjectUrlMock,
    });

    render(
      <MemoryRouter
        initialEntries={['/workspaces/ws_1111222233334444/comparisons/cmp_5555666677778888']}
      >
        <AppRoutes />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('Saved Configuration Snapshot')).toBeInTheDocument();
    });

    const scopeSelect = screen.getByLabelText('Report Scope:');
    fireEvent.change(scopeSelect, { target: { value: 'CHANGED' } });

    fireEvent.click(screen.getByRole('button', { name: /Download Excel/i }));
    await waitFor(() => {
      expect(wsSvc.downloadComparisonXlsx).toHaveBeenCalledWith(
        'ws_1111222233334444',
        'cmp_5555666677778888',
        'CHANGED'
      );
    });

    fireEvent.click(screen.getByRole('button', { name: /Download PDF/i }));
    await waitFor(() => {
      expect(wsSvc.downloadComparisonPdf).toHaveBeenCalledWith(
        'ws_1111222233334444',
        'cmp_5555666677778888',
        'CHANGED'
      );
    });
    clickSpy.mockRestore();
  });

  it('validates Step 6 field selection toggles (Clear All / Select All / require field comparison)', async () => {
    render(
      <MemoryRouter initialEntries={['/compare/new']}>
        <AppRoutes />
      </MemoryRouter>
    );

    fireEvent.change(screen.getByLabelText('Browse file for NOVEMBER / FILE A'), {
      target: { files: [new File(['a'], 'November_2026.xlsx')] },
    });
    fireEvent.change(screen.getByLabelText('Browse file for DECEMBER / FILE B'), {
      target: { files: [new File(['b'], 'December_2026.xlsx')] },
    });
    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Continue to Sheets/i })).toBeEnabled();
    });

    fireEvent.click(screen.getByRole('button', { name: /Continue to Sheets/i }));
    fireEvent.click(screen.getByRole('button', { name: /Continue to Preview/i }));
    await waitFor(() => {
      expect(screen.getByText('001234')).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole('button', { name: /Continue to Map/i }));
    await waitFor(() => {
      expect(screen.getByText(/Suggestions Requiring Manual Confirmation/i)).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole('button', { name: /Confirm Pair/i }));
    fireEvent.click(screen.getByRole('button', { name: /Continue to Identify/i }));
    fireEvent.click(screen.getByRole('button', { name: /^RC Number/i }));
    fireEvent.click(screen.getByRole('button', { name: /Continue to Fields/i }));

    // Clear all compared fields while requireFieldComparison is ON by default
    fireEvent.click(screen.getByRole('button', { name: /Clear All/i }));
    expect(screen.getByText(/0 of 2 selected/i)).toBeInTheDocument();
    expect(
      screen.getByText(/Select at least one comparison field above/i)
    ).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Continue to Review/i })).toBeDisabled();

    // Unchecking allow presence-only mode re-enables Continue to Review
    const requireCheckbox = screen.getByRole('checkbox', {
      name: /Require at least one comparison field/i,
    });
    expect(requireCheckbox).toBeChecked();
    fireEvent.click(requireCheckbox);
    expect(screen.getByRole('button', { name: /Continue to Review/i })).toBeEnabled();

    // Re-checking and clicking Select All validates cleanly
    fireEvent.click(requireCheckbox);
    fireEvent.click(screen.getByRole('button', { name: /Select All/i }));
    expect(screen.getByText(/2 of 2 selected/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Continue to Review/i })).toBeEnabled();
  });

  it('renders dedicated A4 Print Report page with disabled audit-only fields and triggers browser print', async () => {
    const printSpy = vi.spyOn(window, 'print').mockImplementation(() => {});

    render(
      <MemoryRouter
        initialEntries={[
          '/workspaces/ws_1111222233334444/comparisons/cmp_5555666677778888/print',
        ]}
      >
        <AppRoutes />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText(/EXCELCOMPARE — Audit Comparison Report/i)).toBeInTheDocument();
    });
    expect(screen.getByText('ISSUED_DT')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Print \/ Save as PDF/i }));
    expect(printSpy).toHaveBeenCalled();
    printSpy.mockRestore();
  });
});
