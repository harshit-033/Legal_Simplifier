import { useState } from 'react';
import { deleteDocument, processDocument, uploadDocument } from './api/documentsApi';
import { ClauseAnalysisCard } from './components/ClauseAnalysisCard';
import { OriginalClausesPanel, type ActiveSpanTarget } from './components/OriginalClausesPanel';
import { PrintReportView } from './components/PrintReportView';
import { SummaryHeader } from './components/SummaryHeader';
import { UploadPanel } from './components/UploadPanel';
import type { ProcessResponse, UploadResponse } from './types';

export function App() {
  const [zeroRetention, setZeroRetention] = useState(false);
  const [includeHinglish, setIncludeHinglish] = useState(true);
  const [rehydrate, setRehydrate] = useState(false);

  const [uploading, setUploading] = useState(false);
  const [processing, setProcessing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [preAnalysis, setPreAnalysis] = useState<UploadResponse | null>(null);
  const [report, setReport] = useState<ProcessResponse | null>(null);
  const [activeSpanTarget, setActiveSpanTarget] = useState<ActiveSpanTarget | null>(null);

  async function handleIngest(payload: { file?: File | null; text?: string }) {
    setError(null);
    setUploading(true);
    setReport(null);
    setActiveSpanTarget(null);
    try {
      const uploaded = await uploadDocument({
        file: payload.file,
        text: payload.text,
        zeroRetention,
      });
      setPreAnalysis(uploaded);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to scan document.');
    } finally {
      setUploading(false);
    }
  }

  async function handleRunVerification() {
    if (!preAnalysis) return;
    setError(null);
    setProcessing(true);
    try {
      const processed = await processDocument({
        documentId: preAnalysis.document_id,
        mode: 'full',
        includeHinglish,
        rehydrate,
      });
      setReport(processed);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to verify clauses.');
    } finally {
      setProcessing(false);
    }
  }

  function handleReset() {
    if (preAnalysis?.zero_retention && preAnalysis.document_id) {
      void deleteDocument(preAnalysis.document_id).catch(() => {});
    }
    setPreAnalysis(null);
    setReport(null);
    setActiveSpanTarget(null);
    setError(null);
  }

  return (
    <div className="min-h-screen bg-white text-slate-900">
      <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
        {/* Global Header */}
        <header className="no-print mb-8 border-b border-gray-200 pb-5">
          <p className="text-xs font-semibold uppercase tracking-widest text-slate-500">
            Hallucination-Guarded Legal Review
          </p>
          <h1 className="font-serif-editorial mt-1 text-3xl font-semibold tracking-tight text-slate-900">
            Legal Document Simplifier
          </h1>
          <p className="mt-1.5 text-sm text-slate-600">
            Local Indian PII redaction, adversarial hidden-text quarantine, and two-stage hybrid
            verification.
          </p>
        </header>

        {!report ? (
          <UploadPanel
            zeroRetention={zeroRetention}
            onZeroRetentionChange={setZeroRetention}
            includeHinglish={includeHinglish}
            onIncludeHinglishChange={setIncludeHinglish}
            rehydrate={rehydrate}
            onRehydrateChange={setRehydrate}
            uploading={uploading}
            processing={processing}
            preAnalysis={preAnalysis}
            error={error}
            onIngest={handleIngest}
            onRunVerification={handleRunVerification}
            onReset={handleReset}
          />
        ) : (
          <>
            <main className="no-print space-y-6">
              <SummaryHeader report={report} onReset={handleReset} />

              <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
                <div className="lg:col-span-5">
                  <OriginalClausesPanel
                    clauses={report.results}
                    activeTarget={activeSpanTarget}
                  />
                </div>

                <div className="space-y-4 lg:col-span-7">
                  {report.results.map((clause) => {
                    const pageWarnings = (report.security_warnings ?? []).filter(
                      (w) => w.page_number === clause.page_number
                    );
                    return (
                      <ClauseAnalysisCard
                        key={clause.clause_id}
                        clause={clause}
                        pageSecurityWarnings={pageWarnings}
                        onFocusSpan={(target) => setActiveSpanTarget(target)}
                      />
                    );
                  })}
                </div>
              </div>
            </main>

            <PrintReportView report={report} />
          </>
        )}
      </div>
    </div>
  );
}
