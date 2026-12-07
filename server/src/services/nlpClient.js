import { env } from '../config/env.js';

export async function parseFileWithNlp(filename, buffer, mimeType) {
  const form = new FormData();
  const blob = new Blob([new Uint8Array(buffer)], {
    type: mimeType || 'application/octet-stream',
  });
  form.append('file', blob, filename);

  const response = await fetch(`${env.nlpServiceUrl}/parse`, {
    method: 'POST',
    body: form,
  });
  if (!response.ok) {
    const errBody = await response.json().catch(() => ({}));
    const err = new Error(errBody.detail ?? `NLP service returned HTTP ${response.status}`);
    err.status = response.status;
    throw err;
  }
  return response.json();
}

export async function processTextWithNlp(documentName, text) {
  const response = await fetch(`${env.nlpServiceUrl}/process/text`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ document_name: documentName, text }),
  });
  if (!response.ok) {
    const errBody = await response.json().catch(() => ({}));
    const err = new Error(errBody.detail ?? `NLP service returned HTTP ${response.status}`);
    err.status = response.status;
    throw err;
  }
  return response.json();
}

