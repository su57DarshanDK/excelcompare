import { handleUpload } from '@vercel/blob/client';

const ALLOWED_EXTENSIONS = ['.xlsx', '.xls'];
const MAX_UPLOAD_BYTES = 25 * 1024 * 1024;

function isAllowedWorkbookPath(pathname) {
  if (typeof pathname !== 'string' || !pathname.startsWith('direct-uploads/')) {
    return false;
  }
  const lower = pathname.toLowerCase();
  return ALLOWED_EXTENSIONS.some((ext) => lower.endsWith(ext));
}

export async function POST(request) {
  try {
    const body = await request.json();

    const jsonResponse = await handleUpload({
      body,
      request,
      onBeforeGenerateToken: async (pathname) => {
        if (!isAllowedWorkbookPath(pathname)) {
          throw new Error('Only .xlsx and .xls workbooks may be uploaded.');
        }
        return {
          allowedContentTypes: [
            'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            'application/vnd.ms-excel',
            'application/octet-stream',
            'text/html',
          ],
          maximumSizeInBytes: MAX_UPLOAD_BYTES,
          addRandomSuffix: true,
          validUntil: Date.now() + 5 * 60 * 1000,
        };
      },
    });

    return Response.json(jsonResponse);
  } catch (error) {
    const message =
      error instanceof Error ? error.message : 'Unable to authorize private upload.';
    return Response.json(
      {
        status: 'error',
        code: 'BLOB_UPLOAD_AUTH_ERROR',
        message,
      },
      { status: 400 }
    );
  }
}
