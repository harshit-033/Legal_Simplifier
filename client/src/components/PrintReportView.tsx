import type { ProcessResponse } from '../types';

interface PrintReportViewProps {
  report: ProcessResponse;
}

/**
 * Dedicated formal A4 report rendered strictly in @media print.
 */
export function PrintReportView({ report }: PrintReportViewProps) {
  const verifiedCount = report.results.filter((r) => r.final_status === 'verified').length;
  const piiRedacted = Object.values(report.pii_redaction_summary ?? {}).reduce(
    (sum, n) => sum + n,
    0
  );

  return (
    <section className="print-only hidden space-y-6">
      <div className="border-b border-gray-300 pb-4">
        <p className="text-xs uppercase tracking-wider text-slate-500">
          Hallucination-Guarded Legal Document Simplifier — Audit Report
        </p>
        <h1 className="font-serif-editorial text-2xl font-bold text-slate-900">
          {report.document_name}
        </h1>
        <p className="mt-1 text-xs text-slate-600">
          Total Clauses: {report.total_clauses} | Verified: {verifiedCount} | Unverified:{' '}
          {report.total_clauses - verifiedCount} | PII Redacted: {piiRedacted} | Security Warnings:{' '}
          {report.security_warnings.length}
        </p>
      </div>

      {report.security_warnings.length > 0 && (
        <div className="rounded border border-red-300 p-3">
          <h2 className="text-sm font-bold text-red-900">Security Warnings</h2>
          <ul className="mt-1 list-disc pl-5 text-xs text-red-800">
            {report.security_warnings.map((w, idx) => (
              <li key={idx}>
                {w.code} {w.page_number ? `(Page ${w.page_number})` : ''}:{' '}
                {w.reason ?? w.description}
              </li>
            ))}
          </ul>
        </div>
      )}

      <div className="space-y-4">
        {report.results.map((clause) => {
          const lastAttempt = clause.attempts?.[clause.attempts.length - 1];
          const retries = Math.max(0, (clause.attempts?.length ?? 1) - 1);

          return (
            <article
              key={clause.clause_id}
              className="print-avoid-break rounded border border-gray-300 p-3.5"
            >
              <div className="flex items-center justify-between border-b border-gray-200 pb-1.5">
                <span className="font-semibold text-slate-900">
                  {clause.clause_id}
                  {clause.heading ? ` — ${clause.heading}` : ''} (Page {clause.page_number || 1})
                </span>
                <span className="text-xs font-bold uppercase">
                  {clause.final_status === 'verified' ? 'Verified' : 'Unverified'} · Retries:{' '}
                  {retries}
                </span>
              </div>

              <div className="mt-2 space-y-2 text-xs">
                <div>
                  <p className="font-semibold text-slate-600">Original Clause (Redacted):</p>
                  <p className="text-slate-800">{clause.display_text}</p>
                </div>

                <div>
                  <p className="font-semibold text-slate-600">Simplified Output:</p>
                  {clause.final_status === 'verified' && clause.final_english ? (
                    <p className="text-slate-900">{clause.final_english}</p>
                  ) : (
                    <p className="italic text-amber-800">
                      Withheld (Unverified after {retries} retries). Refer to original clause.
                    </p>
                  )}
                </div>

                {clause.final_status === 'verified' && clause.final_hinglish ? (
                  <div>
                    <p className="font-semibold text-slate-600">Hinglish:</p>
                    <p className="text-slate-900">{clause.final_hinglish}</p>
                  </div>
                ) : null}

                {lastAttempt?.generator_output?.verbatim_quotes?.length ? (
                  <div>
                    <p className="font-semibold text-slate-600">Verbatim Quotes:</p>
                    {lastAttempt.generator_output.verbatim_quotes.map((q, idx) => (
                      <p key={idx} className="text-slate-700">
                        [{q.clause_id}] {q.quote}
                      </p>
                    ))}
                  </div>
                ) : null}
              </div>
            </article>
          );
        })}
      </div>
    </section>
  );
}

