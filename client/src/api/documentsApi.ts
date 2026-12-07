import type { ProcessResponse, UploadResponse } from '../types';

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:4000';
export const MAX_UPLOAD_BYTES = 10 * 1024 * 1024;

export async function uploadDocument(params: {
  file?: File | null;
  text?: string;
  documentName?: string;
  zeroRetention: boolean;
}): Promise<UploadResponse> {
  let response: Response;

  if (params.file) {
    if (params.file.size > MAX_UPLOAD_BYTES) {
      throw new Error('Selected file exceeds the 10 MB upload limit.');
    }
    const form = new FormData();
    form.append('file', params.file);
    form.append('zero_retention', String(params.zeroRetention));

    response = await fetch(`${API_BASE}/api/documents/upload`, {
      method: 'POST',
      body: form,
    });
  } else {
    response = await fetch(`${API_BASE}/api/documents/upload`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        document_name: params.documentName || 'pasted-contract.txt',
        text: params.text ?? '',
        zero_retention: params.zeroRetention,
      }),
    });
  }

  if (!response.ok) {
    const err = (await response.json().catch(() => ({}))) as { error?: string };
    throw new Error(err.error ?? `Upload failed (HTTP ${response.status})`);
  }

  return (await response.json()) as UploadResponse;
}

export async function processDocument(params: {
  documentId: string;
  mode?: 'full' | 'verify_only' | 'plain';
  includeHinglish: boolean;
  rehydrate: boolean;
}): Promise<ProcessResponse> {
  const response = await fetch(
    `${API_BASE}/api/documents/${encodeURIComponent(params.documentId)}/process`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        mode: params.mode ?? 'full',
        include_hinglish: params.includeHinglish,
        rehydrate: params.rehydrate,
      }),
    }
  );

  if (!response.ok) {
    const err = (await response.json().catch(() => ({}))) as { error?: string };
    throw new Error(err.error ?? `Verification failed (HTTP ${response.status})`);
  }

  return (await response.json()) as ProcessResponse;
}

export async function deleteDocument(documentId: string): Promise<void> {
  await fetch(`${API_BASE}/api/documents/${encodeURIComponent(documentId)}`, {
    method: 'DELETE',
  });
}
