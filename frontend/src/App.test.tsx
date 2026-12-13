import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { AppRoutes } from './App';
import { TubeCursorScene, hasWebGLSupport } from './components/TubeCursorScene';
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
  mockAutoCompareDone,
  mockMissingResults,
  mockAfterDeleteResults,
  mockAfterDeleteColResults,
  mockPrintReportData,
  mockHistory,
} = vi.hoisted(() => {
  const wbA = {
    workbook_id: 'wb_aaaa1111bbbb2222',
    slot: 'file_a' as const,
    original_filename: 'DailySaleRegister_23_.xls',
    extension: '.xls',
    size_bytes: 2048,
    sha256_digest: 'a'.repeat(64),
    uploaded_at: '2026-12-13T18:01:00Z',
    sheet_count: 1,
    selected_sheet: 'Daily Sale Register',
    warnings: [],
    sheets: [
      {
        name: 'Daily Sale Register',
        row_count: 855,
        column_count: 3,
        header_row_number: 1,
        is_empty: false,
        has_missing_headers: false,
        has_duplicate_headers: false,
        duplicate_header_names: [],
        has_merged_headers: false,
        headers: [],
        warnings: [],
      },
    ],
  };

  const wbB = {
    ...wbA,
    workbook_id: 'wb_cccc3333dddd4444',
    slot: 'file_b' as const,
    original_filename: 'DailySaleRegister_24_.xls',
    sheets: [{ ...wbA.sheets[0], row_count: 632 }],
  };

  const summaryObj = {
    total_file_a_records: 855,
    total_file_b_records: 632,
    matched_records: 608,
    changed_records: 11,
    missing_records: 2,
    new_records: 13,
    duplicate_groups: 0,
    duplicate_rows: 0,
    invalid_file_a_records: 0,
    invalid_file_b_records: 0,
  };

  const cmpSummary = {
    comparison_id: 'cmp_5555666677778888',
    workspace_id: 'ws_1111222233334444',
    status: 'completed',
    baseline_filename: 'DailySaleRegister_23_.xls',
    target_filename: 'DailySaleRegister_24_.xls',
    disabled_comparison_fields: [],
    summary: summaryObj,
    configuration: { identifier_columns: ['PRC_NO'] },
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
      normalization_rules_applied: ['leading_zero_preservation'],
      pairing_strategy: 'Deterministic',
      duplicate_pairing_fallback_groups: 0,
      warnings: [],
    },
    duplicate_groups: [],
    created_at: '2026-12-13T18:03:00Z',
    algorithm_version: '3.0.0',
  };

  const missingRec1 = {
    sl_no: 1,
    result_id: 'res_missing_001',
    classification: 'MISSING' as const,
    duplicate_flags: {
      is_duplicate: false,
      is_duplicate_in_file_a: false,
      is_duplicate_in_file_b: false,
      duplicate_group_id: null,
      file_a_occurrence_count: 1,
      file_b_occurrence_count: 0,
    },
    file_a_sheet: 'Daily Sale Register',
    file_b_sheet: null,
    file_a_row: 4,
    file_b_row: null,
    file_a_original: {
      PRC_NO: '001234',
      NAME: 'Ravi',
      CARD_TYPE: 'A',
      QTY_ENTITLED: '10',
      QTY_ISSUED: '8',
      ISSUED_DT: '2026-11-04',
      UPLOAD_TYPE: 'ONLINE',
    },
    file_b_original: null,
    original_key: { PRC_NO: '001234' },
    original_key_display: '001234',
    normalized_key: '["001234"]',
    matching_relationship: 'unmatched_baseline' as const,
    field_differences: [],
    reason: 'Missing in File B',
  };

  const missingRec2 = {
    ...missingRec1,
    sl_no: 2,
    result_id: 'res_missing_002',
    file_a_row: 8,
    file_a_original: {
      PRC_NO: '005678',
      NAME: 'Kumar',
      CARD_TYPE: 'B',
      QTY_ENTITLED: '20',
      QTY_ISSUED: '20',
      ISSUED_DT: '2026-11-08',
      UPLOAD_TYPE: 'BIOMETRIC',
    },
    original_key: { PRC_NO: '005678' },
    original_key_display: '005678',
    normalized_key: '["005678"]',
  };

  return {
    mockWorkbookA: wbA,
    mockWorkbookB: wbB,
    mockAutoCompareDone: {
      status: 'completed' as const,
      comparison: cmpSummary,
      identifier_column: 'PRC_NO',
      message: "Automatically matched using 'PRC_NO'.",
      candidates: [],
    },
    mockMissingResults: {
      comparison_id: 'cmp_5555666677778888',
      workspace_id: 'ws_1111222233334444',
      page: 1,
      page_size: 50,
      total_items: 621,
      filtered_items: 2,
      total_pages: 1,
      items: [missingRec1, missingRec2],
    },
    mockAfterDeleteResults: {
      comparison_id: 'cmp_5555666677778888',
      workspace_id: 'ws_1111222233334444',
      page: 1,
      page_size: 50,
      total_items: 620,
      filtered_items: 1,
      total_pages: 1,
      items: [{ ...missingRec2, sl_no: 1 }],
    },
    mockAfterDeleteColResults: {
      comparison_id: 'cmp_5555666677778888',
      workspace_id: 'ws_1111222233334444',
      page: 1,
      page_size: 50,
      total_items: 621,
      filtered_items: 2,
      total_pages: 1,
      items: [missingRec1, missingRec2].map((rec) => {
        const { CARD_TYPE: _removed, ...restCols } = rec.file_a_original;
        return { ...rec, file_a_original: restCols };
      }),
    },
    mockPrintReportData: {
      title: 'DailySaleRegister_23_.xls vs DailySaleRegister_24_.xls',
      comparison_id: 'cmp_5555666677778888',
      workspace_id: 'ws_1111222233334444',
      generated_at: '2026-12-13T18:05:00Z',
      comparison_created_at: '2026-12-13T18:03:00Z',
      algorithm_version: '3.0.0',
      baseline_filename: 'DailySaleRegister_23_.xls',
      target_filename: 'DailySaleRegister_24_.xls',
      classification_filter: 'MISSING' as const,
      summary: summaryObj,
      configuration: { identifier_columns: ['PRC_NO'] },
      enabled_comparison_fields: [],
      disabled_comparison_fields: [],
      field_rules: cmpSummary.field_rules,
      diagnostics: cmpSummary.diagnostics,
      duplicate_groups: [],
      records: [missingRec1, missingRec2],
      total_matching_records: 2,
      truncated: false,
    },
    mockHistory: {
      items: [
        {
          comparison_id: 'cmp_5555666677778888',
          workspace_id: 'ws_1111222233334444',
          compared_at: '2026-12-13T18:03:00Z',
          file_a_filename: 'DailySaleRegister_23_.xls',
          file_b_filename: 'DailySaleRegister_24_.xls',
          total_file_a_records: 855,
          total_file_b_records: 632,
          found_in_both_count: 619,
          missing_records_count: 236,
        },
      ],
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
    deleteWorkbookFromWorkspace: vi.fn().mockResolvedValue({
      status: 'deleted',
      workspace_id: 'ws_1111222233334444',
      workbook_id: 'wb_aaaa1111bbbb2222',
      slot: 'file_a',
    }),
    autoCompareWorkbooks: vi.fn().mockResolvedValue(mockAutoCompareDone),
    getComparisonResults: vi.fn().mockResolvedValue(mockMissingResults),
    deleteComparisonResultRow: vi.fn().mockResolvedValue({
      status: 'deleted',
      comparison_id: 'cmp_5555666677778888',
      workspace_id: 'ws_1111222233334444',
      result_id: 'res_missing_001',
      record: mockMissingResults.items[0],
      summary: {
        ...mockAutoCompareDone.comparison.summary,
        missing_records: 1,
      },
    }),
    restoreComparisonResultRow: vi.fn().mockResolvedValue({
      status: 'restored',
      comparison_id: 'cmp_5555666677778888',
      workspace_id: 'ws_1111222233334444',
      result_id: 'res_missing_001',
      record: mockMissingResults.items[0],
      summary: mockAutoCompareDone.comparison.summary,
    }),
    downloadComparisonXlsx: vi.fn().mockResolvedValue({
      blob: new Blob(['xlsx'], {
        type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
      }),
      filename: 'excelcompare_missing_cmp_5555666677778888.xlsx',
    }),
    downloadComparisonPdf: vi.fn().mockResolvedValue({
      blob: new Blob(['%PDF-1.4'], { type: 'application/pdf' }),
      filename: 'excelcompare_missing_cmp_5555666677778888.pdf',
    }),
    getPrintReportData: vi.fn().mockResolvedValue(mockPrintReportData),
    getComparisonHistory: vi.fn().mockResolvedValue(mockHistory),
    deleteComparisonColumn: vi.fn().mockResolvedValue({
      status: 'deleted',
      comparison_id: 'cmp_5555666677778888',
      workspace_id: 'ws_1111222233334444',
      column_name: 'CARD_TYPE',
      affected_records: 2,
      columns: ['PRC_NO', 'NAME', 'QTY_ENTITLED', 'QTY_ISSUED', 'ISSUED_DT', 'UPLOAD_TYPE'],
    }),
    restoreComparisonColumn: vi.fn().mockResolvedValue({
      status: 'restored',
      comparison_id: 'cmp_5555666677778888',
      workspace_id: 'ws_1111222233334444',
      column_name: 'CARD_TYPE',
      affected_records: 2,
      columns: ['PRC_NO', 'NAME', 'CARD_TYPE', 'QTY_ENTITLED', 'QTY_ISSUED', 'ISSUED_DT', 'UPLOAD_TYPE'],
    }),
  };
});

describe('EXCELCOMPARE Master-to-Secondary Missing Records Workflow', () => {
  beforeEach(() => {
    vi.useRealTimers();
    vi.clearAllMocks();
    sessionStorage.clear();
    sessionStorage.setItem('excelcompare.intro_seen.v1', '1');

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
      arc: vi.fn(),
      fill: vi.fn(),
      stroke: vi.fn(),
      createRadialGradient: vi.fn(() => gradientStub),
      fillRect: vi.fn(),
    } as unknown as CanvasRenderingContext2D);

    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        headers: { get: () => 'application/json' },
        json: async () => mockHealthPayload,
      })
    );
  });

  it('connects to /api/health', async () => {
    const health = await fetchHealthStatus();
    expect(health.data.status).toBe('ok');
  });

  it('renders 3-item sidebar and executes File A vs File B one-way comparison with SL No., File A Row No., delete, undo & exports', async () => {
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
      <MemoryRouter initialEntries={['/compare']}>
        <AppRoutes />
      </MemoryRouter>
    );

    // Restored 3-item sidebar only: Dashboard, Compare Files, Comparison History
    const nav = screen.getByRole('navigation', { name: /Main Navigation/i });
    expect(nav).toHaveTextContent('Dashboard');
    expect(nav).toHaveTextContent('Compare Files');
    expect(nav).toHaveTextContent('Comparison History');
    expect(nav).not.toHaveTextContent('Settings');

    expect(screen.getByText('FILE A – MAIN / MASTER FILE')).toBeInTheDocument();
    expect(screen.getByText('FILE B – SECONDARY FILE')).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText('Browse file for FILE A – MAIN / MASTER FILE'), {
      target: { files: [new File(['a'], 'DailySaleRegister (23).xls')] },
    });
    fireEvent.change(screen.getByLabelText('Browse file for FILE B – SECONDARY FILE'), {
      target: { files: [new File(['b'], 'DailySaleRegister (24).xls')] },
    });

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /^COMPARE$/i })).toBeEnabled();
    });

    fireEvent.click(screen.getByRole('button', { name: /^COMPARE$/i }));

    await waitFor(() => {
      expect(screen.getByText('Missing Records (From File A)')).toBeInTheDocument();
      expect(screen.getByText('001234')).toBeInTheDocument();
    });

    // Both mandatory columns must exist in column headers in strict order: SL No. then File A Row No.
    const headers = screen.getAllByRole('columnheader').map((h) => h.textContent?.trim());
    expect(headers.slice(0, 9)).toEqual([
      'SL No.',
      'File A Row No.',
      'PRC_NO',
      'NAME',
      'CARD_TYPE',
      'QTY_ENTITLED',
      'QTY_ISSUED',
      'ISSUED_DT',
      'UPLOAD_TYPE',
    ]);
    expect(screen.queryByText(/New in File 2/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Changed Records/i)).not.toBeInTheDocument();

    // Summary KPIs
    expect(screen.getByText('855')).toBeInTheDocument();
    expect(screen.getByText('632')).toBeInTheDocument();
    expect(screen.getByText('619')).toBeInTheDocument();

    // Delete first row -> confirm dialog identifies complete record & removes ALL its column values; SL No. recalculates & File A Row No. stays
    vi.mocked(wsSvc.getComparisonResults).mockResolvedValueOnce(mockAfterDeleteResults);
    const deleteBtns = screen.getAllByRole('button', { name: /Delete Row/i });
    fireEvent.click(deleteBtns[0]);
    const dialog = screen.getByRole('dialog');
    expect(dialog).toHaveTextContent(/Are you sure you want to delete the complete record 001234\?/i);
    expect(dialog).toHaveTextContent('UPLOAD_TYPE: ONLINE');
    fireEvent.click(screen.getByRole('button', { name: /Confirm Delete/i }));

    await waitFor(() => {
      expect(wsSvc.deleteComparisonResultRow).toHaveBeenCalledWith(
        'ws_1111222233334444',
        'cmp_5555666677778888',
        'res_missing_001'
      );
      expect(screen.queryByText('Ravi')).not.toBeInTheDocument();
      expect(screen.queryByText('ONLINE')).not.toBeInTheDocument();
      expect(screen.getByText('Kumar')).toBeInTheDocument();
    });
    expect(screen.getByRole('button', { name: /^Undo Row$/i })).toBeInTheDocument();

    // Immediate Undo Row restores the entire deleted record back
    fireEvent.click(screen.getByRole('button', { name: /^Undo Row$/i }));
    await waitFor(() => {
      expect(wsSvc.restoreComparisonResultRow).toHaveBeenCalledWith(
        'ws_1111222233334444',
        'cmp_5555666677778888',
        'res_missing_001'
      );
      expect(screen.getByText('Ravi')).toBeInTheDocument();
      expect(screen.getByText('ONLINE')).toBeInTheDocument();
    });

    // Protected system columns (SL No. & File A Row No.) cannot be deleted
    expect(screen.queryByRole('button', { name: /Delete column SL No/i })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Delete column File A Row No/i })).not.toBeInTheDocument();
    const colSelect = screen.getByLabelText('Select column to delete') as HTMLSelectElement;
    const optionValues = Array.from(colSelect.options).map((o) => o.value);
    expect(optionValues).not.toContain('SL No.');
    expect(optionValues).not.toContain('File A Row No.');

    // Delete CARD_TYPE column -> confirmation asks with column name -> disappears -> Undo Column restores it
    vi.mocked(wsSvc.getComparisonResults).mockResolvedValueOnce(mockAfterDeleteColResults);
    fireEvent.change(colSelect, { target: { value: 'CARD_TYPE' } });
    fireEvent.click(screen.getByRole('button', { name: /^Delete Column$/i }));
    const colDialog = screen.getByRole('dialog');
    expect(colDialog).toHaveTextContent(/Are you sure you want to delete the complete column CARD_TYPE\?/i);
    fireEvent.click(screen.getByRole('button', { name: /Confirm Delete Column/i }));

    await waitFor(() => {
      expect(wsSvc.deleteComparisonColumn).toHaveBeenCalledWith(
        'ws_1111222233334444',
        'cmp_5555666677778888',
        'CARD_TYPE'
      );
      expect(screen.queryByRole('button', { name: /Delete column CARD_TYPE/i })).not.toBeInTheDocument();
    });
    expect(screen.getByRole('button', { name: /^Undo Column$/i })).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /^Undo Column$/i }));
    await waitFor(() => {
      expect(wsSvc.restoreComparisonColumn).toHaveBeenCalledWith(
        'ws_1111222233334444',
        'cmp_5555666677778888',
        'CARD_TYPE'
      );
      expect(screen.getByRole('button', { name: /Delete column CARD_TYPE/i })).toBeInTheDocument();
    });

    // Download Missing Excel & Missing PDF
    fireEvent.click(
      screen.getByRole('button', { name: /Download Missing Records as Excel/i })
    );
    await waitFor(() => {
      expect(wsSvc.downloadComparisonXlsx).toHaveBeenCalled();
    });
    fireEvent.click(
      screen.getByRole('button', { name: /Download Missing Records as PDF/i })
    );
    await waitFor(() => {
      expect(wsSvc.downloadComparisonPdf).toHaveBeenCalled();
    });
    clickSpy.mockRestore();
  });

  it('renders Comparison History showing date/time, File A, File B, and missing records count', async () => {
    render(
      <MemoryRouter initialEntries={['/history']}>
        <AppRoutes />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('DailySaleRegister_23_.xls')).toBeInTheDocument();
    });
    expect(screen.getByText('DailySaleRegister_24_.xls')).toBeInTheDocument();
    expect(screen.getByText(/236 missing/i)).toBeInTheDocument();
  });

  it('renders Dashboard and A4 Print Results view with SL No. and File A Row No. columns', async () => {
    const printSpy = vi.spyOn(window, 'print').mockImplementation(() => {});

    const { unmount } = render(
      <MemoryRouter initialEntries={['/dashboard']}>
        <AppRoutes />
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByText(/Your Excel Data\./i)).toBeInTheDocument();
      expect(screen.getByText(/Under Control\./i)).toBeInTheDocument();
    });
    expect(screen.getByRole('button', { name: /Start Comparing/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /View Comparison History/i })).toBeInTheDocument();
    expect(screen.getByText('Quick Comparison')).toBeInTheDocument();
    expect(screen.getByText('Recent Comparison')).toBeInTheDocument();
    expect(screen.getByText('How It Works')).toBeInTheDocument();
    expect(screen.getAllByText('DailySaleRegister_23_.xls').length).toBeGreaterThanOrEqual(1);
    unmount();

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
      expect(screen.getByText(/EXCELCOMPARE — Missing Records Report/i)).toBeInTheDocument();
    });
    const printHeaders = screen
      .getAllByRole('columnheader')
      .map((h) => h.textContent?.trim());
    expect(printHeaders).toEqual([
      'SL No.',
      'File A Row No.',
      'PRC_NO',
      'NAME',
      'CARD_TYPE',
      'QTY_ENTITLED',
      'QTY_ISSUED',
      'ISSUED_DT',
      'UPLOAD_TYPE',
    ]);

    fireEvent.click(screen.getByRole('button', { name: /Print \/ Save as PDF/i }));
    expect(printSpy).toHaveBeenCalled();
    printSpy.mockRestore();
  });

  it('plays cinematic intro on first visit and transitions smoothly to Dashboard without replaying on sidebar navigation or refresh', async () => {
    vi.useFakeTimers();
    sessionStorage.clear();

    const { unmount } = render(
      <MemoryRouter initialEntries={['/']}>
        <AppRoutes />
      </MemoryRouter>
    );

    // 1. First visit shows cinematic intro & tagline
    const introRegion = screen.getByRole('region', { name: /ExcelCompare launch intro/i });
    expect(introRegion).toBeInTheDocument();
    expect(screen.getByText(/COMPARE SMARTER\./i)).toBeInTheDocument();
    expect(screen.getByText(/FIND WHAT'S MISSING\./i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Skip Intro/i })).toBeInTheDocument();

    // 2. Advances ~3.5s -> fades out, marks sessionStorage, unmounts intro & reveals Dashboard
    await vi.advanceTimersByTimeAsync(3600);
    expect(
      screen.queryByRole('region', { name: /ExcelCompare launch intro/i })
    ).not.toBeInTheDocument();
    expect(sessionStorage.getItem('excelcompare.intro_seen.v1')).toBe('1');
    expect(screen.getByText(/Your Excel Data\./i)).toBeInTheDocument();

    // 3. Navigating across Sidebar pages never replays the intro
    vi.useRealTimers();
    const sidebarNav = screen.getByRole('navigation', { name: /Main Navigation/i });
    fireEvent.click(within(sidebarNav).getByRole('link', { name: /^Compare Files$/i }));
    await waitFor(() => {
      expect(screen.getByText('FILE A – MAIN / MASTER FILE')).toBeInTheDocument();
    });
    expect(
      screen.queryByRole('region', { name: /ExcelCompare launch intro/i })
    ).not.toBeInTheDocument();

    fireEvent.click(within(sidebarNav).getByRole('link', { name: /^Comparison History$/i }));
    await waitFor(() => {
      expect(screen.getByText('DailySaleRegister_23_.xls')).toBeInTheDocument();
    });
    expect(
      screen.queryByRole('region', { name: /ExcelCompare launch intro/i })
    ).not.toBeInTheDocument();

    // 4. Refresh within the same browser session skips the intro automatically
    unmount();
    render(
      <MemoryRouter initialEntries={['/']}>
        <AppRoutes />
      </MemoryRouter>
    );
    expect(
      screen.queryByRole('region', { name: /ExcelCompare launch intro/i })
    ).not.toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByText(/Your Excel Data\./i)).toBeInTheDocument();
    });
  });

  it('supports Skip Intro immediately and respects prefers-reduced-motion', async () => {
    vi.useFakeTimers();
    sessionStorage.clear();

    const { unmount } = render(
      <MemoryRouter initialEntries={['/']}>
        <AppRoutes />
      </MemoryRouter>
    );
    expect(
      screen.getByRole('region', { name: /ExcelCompare launch intro/i })
    ).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Skip Intro/i }));
    await vi.advanceTimersByTimeAsync(400);
    expect(
      screen.queryByRole('region', { name: /ExcelCompare launch intro/i })
    ).not.toBeInTheDocument();
    expect(sessionStorage.getItem('excelcompare.intro_seen.v1')).toBe('1');
    unmount();
    vi.useRealTimers();

    // Reduced-motion skips intro even with clean sessionStorage
    sessionStorage.clear();
    Object.defineProperty(window, 'matchMedia', {
      writable: true,
      value: vi.fn().mockImplementation((query: string) => ({
        matches: query.includes('prefers-reduced-motion'),
        media: query,
        onchange: null,
        addListener: vi.fn(),
        removeListener: vi.fn(),
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
        dispatchEvent: vi.fn(),
      })),
    });

    render(
      <MemoryRouter initialEntries={['/']}>
        <AppRoutes />
      </MemoryRouter>
    );
    expect(
      screen.queryByRole('region', { name: /ExcelCompare launch intro/i })
    ).not.toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByText(/Your Excel Data\./i)).toBeInTheDocument();
    });
  });

  it('falls back cleanly to KineticGrid when WebGL is unavailable and protects hero controls', async () => {
    expect(hasWebGLSupport()).toBe(false);

    const onUnavailable = vi.fn();
    const { container } = render(<TubeCursorScene onWebGLUnavailable={onUnavailable} />);
    await waitFor(() => {
      expect(onUnavailable).toHaveBeenCalledTimes(1);
    });
    expect(container.querySelector('[data-testid="tube-cursor-scene"]')).toBeNull();

    // Dashboard hero and KineticGrid render without errors in WebGL fallback mode
    sessionStorage.setItem('excelcompare.intro_seen.v1', '1');
    render(
      <MemoryRouter initialEntries={['/dashboard']}>
        <AppRoutes />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText(/Your Excel Data\./i)).toBeInTheDocument();
    });
    expect(screen.getByRole('link', { name: /Start Comparing/i })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /View Comparison History/i })).toBeInTheDocument();
    expect(document.querySelector('canvas[aria-hidden="true"]')).toBeInTheDocument();
  });
});
