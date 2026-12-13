import { beforeEach, describe, expect, it, vi } from 'vitest';
import { uploadWorkbookToWorkspace } from './workspaceService';
import * as healthService from './healthService';
import * as apiClient from './apiClient';
import * as vercelBlobClient from '@vercel/blob/client';

vi.mock('@vercel/blob/client', () => ({
  upload: vi.fn(),
}));

describe('Vercel direct private Blob upload routing', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('uses direct private Vercel Blob upload + /from-blob registration when >4MB and enabled', async () => {
    vi.spyOn(healthService, 'fetchHealthStatus').mockResolvedValue({
      latencyMs: 12,
      data: {
        status: 'ok',
        service: 'EXCELCOMPARE',
        version: '0.1.0',
        environment: 'production',
        phase: 'Phase 1 - Foundation',
        timestamp: '2026-12-13T18:00:00Z',
        database: { status: 'connected', engine: 'postgresql' },
        storage: {
          mode: 'vercel_blob',
          direct_upload_enabled: true,
          direct_upload_threshold_mb: 4,
        },
        upload_policy: {
          max_upload_size_mb: 25,
          allowed_extensions: ['.xls', '.xlsx'],
          source_files_immutable: true,
          auto_cleanup_enabled: true,
        },
      },
    });

    const uploadMock = vi.mocked(vercelBlobClient.upload).mockResolvedValue({
      url: 'https://unitstore.private.blob.vercel-storage.com/direct-uploads/LargeMaster.xlsx',
      downloadUrl:
        'https://unitstore.private.blob.vercel-storage.com/direct-uploads/LargeMaster.xlsx',
      pathname: 'direct-uploads/LargeMaster.xlsx',
      contentType:
        'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
      contentDisposition: 'attachment; filename="LargeMaster.xlsx"',
      etag: '"etag-123"',
    });

    const apiPostSpy = vi.spyOn(apiClient, 'apiPost').mockResolvedValue({
      workbook_id: 'wb_large1234',
      slot: 'file_a',
      original_filename: 'LargeMaster.xlsx',
      extension: '.xlsx',
      size_bytes: 5 * 1024 * 1024,
      sha256_digest: 'sha',
      uploaded_at: '2026-12-13T18:01:00Z',
      sheet_count: 1,
      selected_sheet: 'Sheet1',
      sheets: [],
      warnings: [],
    });

    const directSpy = vi.spyOn(apiClient, 'apiUploadWithProgress');

    const bigBuffer = new Uint8Array(5 * 1024 * 1024);
    const bigFile = new File([bigBuffer], 'LargeMaster.xlsx', {
      type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    });

    const progressUpdates: number[] = [];
    const summary = await uploadWorkbookToWorkspace(
      'ws_vercel_1234',
      'file_a',
      bigFile,
      (pct) => progressUpdates.push(pct)
    );

    expect(summary.workbook_id).toBe('wb_large1234');
    expect(uploadMock).toHaveBeenCalledTimes(1);
    expect(uploadMock.mock.calls[0][2]).toMatchObject({
      access: 'private',
      handleUploadUrl: '/api/blob/upload',
    });
    expect(apiPostSpy).toHaveBeenCalledWith(
      '/workspaces/ws_vercel_1234/workbooks/from-blob',
      {
        slot: 'file_a',
        blob_url:
          'https://unitstore.private.blob.vercel-storage.com/direct-uploads/LargeMaster.xlsx',
        original_filename: 'LargeMaster.xlsx',
        size_bytes: 5 * 1024 * 1024,
      }
    );
    expect(directSpy).not.toHaveBeenCalled();
    expect(progressUpdates).toContain(100);
  });

  it('uses standard /workbooks multipart upload when file <= 4MB', async () => {
    const healthSpy = vi.spyOn(healthService, 'fetchHealthStatus');
    const uploadSpy = vi
      .spyOn(apiClient, 'apiUploadWithProgress')
      .mockResolvedValue({
        workbook_id: 'wb_small1234',
        slot: 'file_b',
        original_filename: 'SmallSecondary.xlsx',
        extension: '.xlsx',
        size_bytes: 1024,
        sha256_digest: 'sha',
        uploaded_at: '2026-12-13T18:01:00Z',
        sheet_count: 1,
        selected_sheet: 'Sheet1',
        sheets: [],
        warnings: [],
      });

    const smallFile = new File([new Uint8Array(1024)], 'SmallSecondary.xlsx');
    const summary = await uploadWorkbookToWorkspace(
      'ws_vercel_1234',
      'file_b',
      smallFile
    );

    expect(summary.workbook_id).toBe('wb_small1234');
    expect(healthSpy).not.toHaveBeenCalled();
    expect(uploadSpy).toHaveBeenCalledTimes(1);
    expect(uploadSpy.mock.calls[0][0]).toBe('/workspaces/ws_vercel_1234/workbooks');
  });
});
