import type { ApiErrorResponse, ErrorDetail } from '../types/api';

const DEFAULT_API_BASE_URL = '/api';
const REQUEST_TIMEOUT_MS = 55000;

export class ApiClientError extends Error {
  public readonly statusCode: number;
  public readonly code: string;
  public readonly requestId?: string;
  public readonly details: ErrorDetail[];

  constructor(
    message: string,
    statusCode: number,
    code = 'API_ERROR',
    requestId?: string,
    details: ErrorDetail[] = []
  ) {
    super(message);
    this.name = 'ApiClientError';
    this.statusCode = statusCode;
    this.code = code;
    this.requestId = requestId;
    this.details = details;
  }
}

export function getApiBaseUrl(): string {
  const configured = import.meta.env.VITE_API_BASE_URL;
  if (typeof configured === 'string' && configured.trim().length > 0) {
    return configured.trim().replace(/\/+$/, '');
  }
  return DEFAULT_API_BASE_URL;
}

function buildUrl(path: string): string {
  const normalizedPath = path.startsWith('/') ? path : `/${path}`;
  return `${getApiBaseUrl()}${normalizedPath}`;
}

async function parseErrorResponse(response: Response): Promise<ApiClientError> {
  const contentType = response.headers.get('content-type') || '';
  if (contentType.includes('application/json')) {
    const errorBody = (await response.json()) as Partial<ApiErrorResponse>;
    return new ApiClientError(
      errorBody.message || `Request failed with status ${response.status}`,
      response.status,
      errorBody.code || `HTTP_${response.status}`,
      errorBody.request_id,
      errorBody.details || []
    );
  }
  return new ApiClientError(
    `Request failed with status ${response.status}`,
    response.status
  );
}

async function apiRequest<T>(
  method: 'GET' | 'POST' | 'DELETE',
  path: string,
  body?: unknown,
  signal?: AbortSignal
): Promise<T> {
  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

  const combinedSignal = signal
    ? AbortSignal.any([signal, controller.signal])
    : controller.signal;

  const headers: Record<string, string> = {
    Accept: 'application/json',
  };
  if (body !== undefined) {
    headers['Content-Type'] = 'application/json';
  }

  try {
    const response = await fetch(buildUrl(path), {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
      signal: combinedSignal,
    });

    if (!response.ok) {
      throw await parseErrorResponse(response);
    }

    const contentType = response.headers.get('content-type') || '';
    if (!contentType.includes('application/json')) {
      throw new ApiClientError(
        'Expected JSON response from backend API.',
        response.status,
        'INVALID_CONTENT_TYPE'
      );
    }

    return (await response.json()) as T;
  } catch (err) {
    if (err instanceof ApiClientError) {
      throw err;
    }
    if (err instanceof DOMException && err.name === 'AbortError') {
      throw new ApiClientError(
        'Backend request timed out or was cancelled.',
        0,
        'REQUEST_TIMEOUT'
      );
    }
    throw new ApiClientError(
      err instanceof Error ? err.message : 'Unable to reach EXCELCOMPARE backend.',
      0,
      'NETWORK_ERROR'
    );
  } finally {
    window.clearTimeout(timeout);
  }
}

export function apiGet<T>(path: string, signal?: AbortSignal): Promise<T> {
  return apiRequest<T>('GET', path, undefined, signal);
}

export function apiPost<T>(
  path: string,
  body?: unknown,
  signal?: AbortSignal
): Promise<T> {
  return apiRequest<T>('POST', path, body, signal);
}

export function apiDelete<T>(path: string, signal?: AbortSignal): Promise<T> {
  return apiRequest<T>('DELETE', path, undefined, signal);
}

async function executeBlobDownload(
  method: 'GET' | 'POST',
  path: string,
  fallbackFilename: string,
  body?: unknown
): Promise<{ blob: Blob; filename: string }> {
  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), 60000);

  try {
    const headers: Record<string, string> = {};
    if (body !== undefined) {
      headers['Content-Type'] = 'application/json';
    }
    const response = await fetch(buildUrl(path), {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
      signal: controller.signal,
    });

    if (!response.ok) {
      throw await parseErrorResponse(response);
    }

    const disposition = response.headers.get('content-disposition') || '';
    const match = disposition.match(/filename="?([^"]+)"?/i);
    const filename = match?.[1] || fallbackFilename;
    const blob = await response.blob();
    return { blob, filename };
  } catch (err) {
    if (err instanceof ApiClientError) throw err;
    if (err instanceof DOMException && err.name === 'AbortError') {
      throw new ApiClientError('Report export timed out.', 0, 'REQUEST_TIMEOUT');
    }
    throw new ApiClientError(
      err instanceof Error ? err.message : 'Failed to download report.',
      0,
      'NETWORK_ERROR'
    );
  } finally {
    window.clearTimeout(timeout);
  }
}

export function apiDownloadBlob(
  path: string,
  fallbackFilename: string
): Promise<{ blob: Blob; filename: string }> {
  return executeBlobDownload('GET', path, fallbackFilename);
}

export function apiDownloadBlobPost(
  path: string,
  body: unknown,
  fallbackFilename: string
): Promise<{ blob: Blob; filename: string }> {
  return executeBlobDownload('POST', path, fallbackFilename, body);
}

export function apiUploadWithProgress<T>(
  path: string,
  formData: FormData,
  onProgress?: (percent: number) => void
): Promise<T> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open('POST', buildUrl(path));
    xhr.setRequestHeader('Accept', 'application/json');

    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable && onProgress) {
        const pct = Math.min(99, Math.round((event.loaded / event.total) * 100));
        onProgress(pct);
      }
    };

    xhr.onload = () => {
      onProgress?.(100);
      const text = xhr.responseText || '';
      let parsed: unknown = null;
      try {
        parsed = text ? JSON.parse(text) : null;
      } catch {
        parsed = null;
      }

      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(parsed as T);
        return;
      }

      const errorBody = parsed as Partial<ApiErrorResponse> | null;
      reject(
        new ApiClientError(
          errorBody?.message || `Upload failed with status ${xhr.status}`,
          xhr.status,
          errorBody?.code || `HTTP_${xhr.status}`,
          errorBody?.request_id,
          errorBody?.details || []
        )
      );
    };

    xhr.onerror = () => {
      reject(
        new ApiClientError(
          'Network error while uploading workbook to backend.',
          0,
          'NETWORK_ERROR'
        )
      );
    };

    xhr.ontimeout = () => {
      reject(
        new ApiClientError(
          'Workbook upload timed out.',
          0,
          'REQUEST_TIMEOUT'
        )
      );
    };

    xhr.timeout = 60000;
    xhr.send(formData);
  });
}
