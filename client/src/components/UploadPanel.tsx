import { useState, type ChangeEvent, type DragEvent, type FormEvent } from 'react';
import { FileUp, Lock, ShieldCheck, ShieldAlert, Play, X } from 'lucide-react';
import { MAX_UPLOAD_BYTES } from '../api/documentsApi';
import type { UploadResponse } from '../types';
import { SemanticBadge } from './SemanticBadge';

interface UploadPanelProps {
  zeroRetention: boolean;
  onZeroRetentionChange: (val: boolean) => void;
  includeHinglish: boolean;
  onIncludeHinglishChange: (val: boolean) => void;
  rehydrate: boolean;
  onRehydrateChange: (val: boolean) => void;
  uploading: boolean;
  processing: boolean;
  preAnalysis: UploadResponse | null;
  error: string | null;
  onIngest: (payload: { file?: File | null; text?: string }) => Promise<void>;
  onRunVerification: () => Promise<void>;
  onReset: () => void;
}

export function UploadPanel({
  zeroRetention,
  onZeroRetentionChange,
  includeHinglish,
  onIncludeHinglishChange,
  rehydrate,
  onRehydrateChange,
  uploading,
  processing,
  preAnalysis,
  error,
  onIngest,
  onRunVerification,
  onReset,
}: UploadPanelProps) {
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [pastedText, setPastedText] = useState('');
  const [dragActive, setDragActive] = useState(false);
  const [localError, setLocalError] = useState<string | null>(null);

  function validateAndSelectFile(file: File | null) {
    setLocalError(null);
    if (!file) {
      setSelectedFile(null);
      return;
    }
    if (file.size > MAX_UPLOAD_BYTES) {
      setLocalError('Selected file exceeds the 10 MB upload limit.');
      setSelectedFile(null);
      return;
    }
    setSelectedFile(file);
  }

  function handleFileInput(e: ChangeEvent<HTMLInputElement>) {
    validateAndSelectFile(e.target.files?.[0] ?? null);
  }

  function handleDrop(e: DragEvent<HTMLLabelElement>) {
    e.preventDefault();
    setDragActive(false);
    const dropped = e.dataTransfer.files?.[0] ?? null;
    validateAndSelectFile(dropped);
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setLocalError(null);
    await onIngest({
      file: selectedFile,
      text: selectedFile ? undefined : pastedText,
    });
  }

  const totalRedacted = preAnalysis
    ? Object.values(preAnalysis.pii_redaction_summary).reduce((acc, n) => acc + n, 0)
    : 0;

  return (
    <section className="no-print space-y-6">
      {/* Privacy Reminder Notice */}
      <div className="flex items-start gap-3 rounded-lg border border-gray-200 bg-slate-50/70 px-4 py-3 text-sm text-slate-700">
        <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-emerald-700" />
        <div>
          <span className="font-medium text-slate-900">
            PII is automatically masked locally before AI analysis.
          </span>{' '}
          Aadhaar, PAN, phone numbers, bank/IFSC details, emails, and person names are tokenized
          locally before any external model receives clause text.
        </div>
      </div>

      {/* Upload Form */}
      <form
        onSubmit={handleSubmit}
        className="rounded-xl border border-gray-200 bg-white p-6 shadow-xs space-y-5"
      >
        <div className="flex flex-col gap-1 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h2 className="font-serif-editorial text-lg font-semibold text-slate-900">
              1. Upload Contract or Terms of Service
            </h2>
            <p className="text-sm text-slate-500">
              Supports PDF and DOCX up to 10 MB, or paste clauses directly below.
            </p>
          </div>

          <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-gray-200 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-700">
            <Lock className="h-3.5 w-3.5 text-slate-600" />
            <input
              type="checkbox"
              checked={zeroRetention}
              onChange={(e) => onZeroRetentionChange(e.target.checked)}
              className="h-3.5 w-3.5 accent-slate-900"
            />
            Zero-Retention Privacy Mode
          </label>
        </div>

        {/* Drag and Drop Area */}
        <label
          htmlFor="contract-file-input"
          onDragOver={(e) => {
            e.preventDefault();
            setDragActive(true);
          }}
          onDragLeave={() => setDragActive(false)}
          onDrop={handleDrop}
          className={`flex cursor-pointer flex-col items-center justify-center rounded-lg border border-dashed px-6 py-8 text-center transition ${
            dragActive
              ? 'border-slate-800 bg-slate-50'
              : 'border-gray-300 bg-white hover:border-slate-400 hover:bg-slate-50/50'
          }`}
        >
          <FileUp className="mb-2 h-7 w-7 text-slate-500" />
          {selectedFile ? (
            <div className="space-y-1">
              <p className="text-sm font-semibold text-slate-900">{selectedFile.name}</p>
              <p className="text-xs text-slate-500">
                {(selectedFile.size / 1024).toFixed(1)} KB — ready for local PII & hidden-text scan
              </p>
            </div>
          ) : (
            <div className="space-y-1">
              <p className="text-sm font-medium text-slate-800">
                Drag and drop a PDF or DOCX file here, or click to browse
              </p>
              <p className="text-xs text-slate-500">Maximum file size: 10 MB</p>
            </div>
          )}
          <input
            id="contract-file-input"
            type="file"
            accept=".pdf,.docx"
            onChange={handleFileInput}
            className="sr-only"
          />
        </label>

        {selectedFile ? (
          <div className="flex justify-end">
            <button
              type="button"
              onClick={() => setSelectedFile(null)}
              className="inline-flex items-center gap-1 text-xs font-medium text-slate-600 hover:text-slate-900"
            >
              <X className="h-3.5 w-3.5" />
              Remove selected file
            </button>
          </div>
        ) : (
          <div>
            <label htmlFor="pasted-clauses" className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-slate-500">
              Or paste contract text
            </label>
            <textarea
              id="pasted-clauses"
              rows={4}
              value={pastedText}
              onChange={(e) => setPastedText(e.target.value)}
              placeholder="1. Payment Terms&#10;Tenant shall pay Rs. 25,000 within 15 days..."
              className="w-full rounded-lg border border-gray-200 bg-white p-3 text-sm text-slate-800 placeholder:text-slate-400 focus:border-slate-500 focus:outline-none"
            />
          </div>
        )}

        <div className="flex flex-wrap items-center justify-between gap-4 border-t border-gray-100 pt-4">
          <div className="flex flex-wrap items-center gap-5 text-sm text-slate-700">
            <label className="inline-flex items-center gap-2">
              <input
                type="checkbox"
                checked={includeHinglish}
                onChange={(e) => onIncludeHinglishChange(e.target.checked)}
                className="h-4 w-4 accent-slate-900"
              />
              Generate verified Hinglish
            </label>
            <label className="inline-flex items-center gap-2">
              <input
                type="checkbox"
                checked={rehydrate}
                onChange={(e) => onRehydrateChange(e.target.checked)}
                className="h-4 w-4 accent-slate-900"
              />
              Re-hydrate PII in display
            </label>
          </div>

          <button
            type="submit"
            disabled={uploading || (!selectedFile && !pastedText.trim())}
            className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white transition hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-45"
          >
            {uploading ? 'Scanning & Redacting...' : 'Scan & Redact Locally'}
          </button>
        </div>
      </form>

      {/* Error Box */}
      {(localError || error) && (
        <div
          role="alert"
          className="flex items-start gap-3 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-900"
        >
          <SemanticBadge variant="Security Warning" />
          <span>{localError || error}</span>
        </div>
      )}

      {/* Pre-Analysis Security & PII Summary Drawer */}
      {preAnalysis && (
        <aside
          aria-label="Pre-Analysis Security and PII Summary"
          className="rounded-xl border border-gray-200 bg-white p-6 shadow-xs space-y-4"
        >
          <div className="flex flex-col gap-3 border-b border-gray-100 pb-4 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                Pre-Analysis Security &amp; PII Summary
              </p>
              <h3 className="font-serif-editorial text-lg font-semibold text-slate-900">
                {preAnalysis.document_name}
              </h3>
              <p className="text-xs text-slate-500">
                {preAnalysis.total_pages} page(s) · {preAnalysis.total_clauses} clause(s) segmented ·{' '}
                {preAnalysis.zero_retention ? 'Zero-Retention Active' : 'Standard Retention'}
              </p>
            </div>

            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={onReset}
                className="rounded-lg border border-gray-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                Reset
              </button>
              <button
                type="button"
                disabled={processing}
                onClick={onRunVerification}
                className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
              >
                <Play className="h-3.5 w-3.5" />
                {processing ? 'Running 2-Stage Verification...' : 'Run Verified Simplification'}
              </button>
            </div>
          </div>

          <div className="grid gap-4 md:grid-cols-2">
            {/* PII Redaction Breakdown */}
            <div className="rounded-lg border border-gray-200 bg-slate-50/50 p-4">
              <div className="mb-2 flex items-center justify-between">
                <h4 className="text-xs font-semibold uppercase tracking-wide text-slate-600">
                  Local PII Tokens Masked
                </h4>
                <span className="rounded-full bg-slate-200 px-2 py-0.5 text-xs font-semibold text-slate-800">
                  {totalRedacted} total
                </span>
              </div>
              {totalRedacted === 0 ? (
                <p className="text-sm text-slate-500">No PII entities detected in document text.</p>
              ) : (
                <div className="flex flex-wrap gap-2">
                  {Object.entries(preAnalysis.pii_redaction_summary).map(([label, count]) => (
                    <span
                      key={label}
                      className="inline-flex items-center gap-1.5 rounded-md border border-gray-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700"
                    >
                      <span className="font-mono text-slate-900">[{label}]</span>
                      <span className="text-slate-500">×{count}</span>
                    </span>
                  ))}
                </div>
              )}
            </div>

            {/* Hidden-Text & Injection Quarantine Breakdown */}
            <div className="rounded-lg border border-gray-200 bg-slate-50/50 p-4">
              <div className="mb-2 flex items-center justify-between">
                <h4 className="text-xs font-semibold uppercase tracking-wide text-slate-600">
                  Hidden-Text &amp; Injection Quarantine
                </h4>
                {preAnalysis.security_warnings.length > 0 ? (
                  <SemanticBadge variant="Security Warning" />
                ) : (
                  <span className="text-xs font-medium text-emerald-700">Clean</span>
                )}
              </div>

              {preAnalysis.security_warnings.length === 0 ? (
                <p className="text-sm text-slate-500">
                  No hidden spans, zero-opacity text, microtext, or prompt-injection payloads found.
                </p>
              ) : (
                <ul className="space-y-2 text-xs text-red-900">
                  {preAnalysis.security_warnings.map((w, idx) => (
                    <li
                      key={`${w.code}-${idx}`}
                      className="rounded-md border border-red-200 bg-red-50 px-3 py-2"
                    >
                      <div className="flex items-center gap-1.5 font-semibold">
                        <ShieldAlert className="h-3.5 w-3.5 shrink-0 text-red-700" />
                        <span>{w.code}</span>
                        {w.page_number ? (
                          <span className="text-red-700">(Page {w.page_number})</span>
                        ) : null}
                      </div>
                      <p className="mt-0.5 text-red-800">{w.reason ?? w.description}</p>
                      {w.quarantined_snippet ? (
                        <p className="mt-1 font-mono text-[11px] text-red-700">
                          Quarantined: {w.quarantined_snippet}
                        </p>
                      ) : null}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        </aside>
      )}
    </section>
  );
}

