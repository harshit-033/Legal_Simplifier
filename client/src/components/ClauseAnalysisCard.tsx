import { useState } from 'react';
import { ChevronDown, ChevronUp, Quote } from 'lucide-react';
import type { ClauseProcessResult, SecurityWarning } from '../types';
import type { ActiveSpanTarget } from './OriginalClausesPanel';
import { SemanticBadge } from './SemanticBadge';

interface ClauseAnalysisCardProps {
  clause: ClauseProcessResult;
  pageSecurityWarnings: SecurityWarning[];
  onFocusSpan: (target: ActiveSpanTarget) => void;
}

export function ClauseAnalysisCard({
  clause,
  pageSecurityWarnings,
  onFocusSpan,
}: ClauseAnalysisCardProps) {
  const [lang, setLang] = useState<'en' | 'hi'>('en');
  const [auditOpen, setAuditOpen] = useState(false);

  const isVerified = clause.final_status === 'verified';
  const hinglishAvailable =
    isVerified && clause.hinglish_check_passed === true && Boolean(clause.final_hinglish);

  const lastAttempt = clause.attempts?.[clause.attempts.length - 1];
  const citedIds = lastAttempt?.generator_output?.cited_clause_ids ?? [];
  const quotes = lastAttempt?.generator_output?.verbatim_quotes ?? [];
  const retriesUsed = Math.max(0, (clause.attempts?.length ?? 1) - 1);

  const displayBody =
    lang === 'hi' && hinglishAvailable ? clause.final_hinglish : clause.final_english;

  return (
    <article className="rounded-xl border border-gray-200 bg-white p-5 shadow-xs">
      {/* Card Header */}
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-gray-100 pb-3">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-mono text-xs font-semibold text-slate-500">
              {clause.clause_id}
            </span>
            <SemanticBadge variant={isVerified ? 'Verified' : 'Unverified'} />
            {pageSecurityWarnings.length > 0 && <SemanticBadge variant="Security Warning" />}
          </div>
          {clause.heading ? (
            <h4 className="mt-1 text-sm font-semibold text-slate-900">{clause.heading}</h4>
          ) : null}
        </div>

        {/* English / Hinglish Toggle */}
        <div
          className="inline-flex rounded-lg border border-gray-200 bg-slate-50 p-0.5 text-xs"
          role="group"
          aria-label="Language toggle"
        >
          <button
            type="button"
            onClick={() => setLang('en')}
            className={`rounded-md px-2.5 py-1 font-medium transition ${
              lang === 'en'
                ? 'bg-white text-slate-900 shadow-xs'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            English
          </button>
          <button
            type="button"
            disabled={!hinglishAvailable}
            title={
              hinglishAvailable
                ? 'Switch to verified Roman-script Hinglish'
                : 'Hinglish unavailable (requires verified clause and passed invariant check)'
            }
            onClick={() => setLang('hi')}
            className={`rounded-md px-2.5 py-1 font-medium transition disabled:cursor-not-allowed disabled:opacity-45 ${
              lang === 'hi' && hinglishAvailable
                ? 'bg-white text-slate-900 shadow-xs'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            Hinglish
          </button>
        </div>
      </div>

      {/* Explanation or Honest Abstention */}
      <div className="mt-3.5">
        {isVerified && displayBody ? (
          <p className="text-sm leading-relaxed text-slate-800">{displayBody}</p>
        ) : (
          <div className="rounded-lg border border-amber-200 bg-amber-50/70 px-3.5 py-2.5 text-sm text-amber-900">
            Verification failed after {retriesUsed} self-correction{' '}
            {retriesUsed === 1 ? 'retry' : 'retries'}. The AI draft has been withheld—please read
            the highlighted original clause in the left panel.
          </div>
        )}
      </div>

      {/* Interactive Cited Quotes & Cross-Reference Pills */}
      {(quotes.length > 0 || clause.cross_references?.length > 0) && (
        <div className="mt-3.5 flex flex-wrap items-center gap-2">
          {quotes.map((q, idx) => (
            <button
              key={`${q.clause_id}-${idx}`}
              type="button"
              onClick={() => onFocusSpan({ clauseId: q.clause_id, quote: q.quote })}
              className="inline-flex max-w-full items-center gap-1.5 rounded-md border border-gray-200 bg-slate-50 px-2.5 py-1 text-left text-xs text-slate-700 transition hover:border-amber-300 hover:bg-amber-50"
            >
              <Quote className="h-3 w-3 shrink-0 text-amber-700" />
              <span className="font-mono font-semibold text-slate-900">{q.clause_id}:</span>
              <span className="truncate max-w-[260px]">{q.quote}</span>
            </button>
          ))}

          {clause.cross_references?.map((ref) => (
            <button
              key={ref}
              type="button"
              onClick={() => onFocusSpan({ clauseId: clause.clause_id, quote: ref })}
              className="rounded-md border border-gray-200 bg-white px-2 py-1 text-xs font-medium text-slate-600 hover:border-slate-400 hover:text-slate-900"
            >
              Ref: {ref}
            </button>
          ))}
        </div>
      )}

      {/* Expandable Verification Audit Trail */}
      <div className="mt-4 border-t border-gray-100 pt-3">
        <button
          type="button"
          onClick={() => setAuditOpen((prev) => !prev)}
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-600 hover:text-slate-900"
        >
          {auditOpen ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
          Verification Audit Trail (Retries used: {retriesUsed}/3)
        </button>

        {auditOpen && (
          <div className="mt-3 space-y-3 rounded-lg border border-gray-200 bg-slate-50/60 p-3.5 text-xs text-slate-700">
            <div className="grid gap-2 sm:grid-cols-2">
              <div>
                <span className="font-semibold text-slate-900">Cited Clause ID(s): </span>
                <span className="font-mono">
                  {citedIds.length > 0 ? citedIds.join(', ') : 'None'}
                </span>
              </div>
              <div>
                <span className="font-semibold text-slate-900">Retries Used: </span>
                <span>{retriesUsed} (0–3 bounded loop)</span>
              </div>
            </div>

            {quotes.length > 0 && (
              <div>
                <p className="font-semibold text-slate-900">Verbatim Supporting Quote(s):</p>
                <ul className="mt-1 space-y-1">
                  {quotes.map((q, idx) => (
                    <li key={idx} className="rounded border border-gray-200 bg-white px-2.5 py-1.5">
                      <span className="font-mono font-semibold">{q.clause_id}: </span>
                      <span>{q.quote}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {lastAttempt?.deterministic_report && (
              <div>
                <p className="font-semibold text-slate-900">
                  Stage 1 Deterministic Gate (ID / Quote / Numbers / Negation):{' '}
                  <span
                    className={
                      lastAttempt.deterministic_report.passed
                        ? 'text-emerald-700'
                        : 'text-amber-700'
                    }
                  >
                    {lastAttempt.deterministic_report.passed ? 'PASSED' : 'FAILED'}
                  </span>
                </p>
                {lastAttempt.deterministic_report.failures?.length > 0 && (
                  <ul className="mt-1 list-disc pl-4 text-amber-800">
                    {lastAttempt.deterministic_report.failures.map((f, idx) => (
                      <li key={idx}>{f}</li>
                    ))}
                  </ul>
                )}
              </div>
            )}

            {lastAttempt?.semantic_judge_report && (
              <div>
                <p className="font-semibold text-slate-900">
                  Stage 2 Cross-Model Semantic Judge:{' '}
                  <span
                    className={
                      lastAttempt.semantic_judge_report.passed
                        ? 'text-emerald-700'
                        : 'text-amber-700'
                    }
                  >
                    {lastAttempt.semantic_judge_report.verdict.toUpperCase()}
                  </span>
                </p>
                {lastAttempt.semantic_judge_report.claims?.length > 0 && (
                  <ul className="mt-1 space-y-1">
                    {lastAttempt.semantic_judge_report.claims.map((c, idx) => (
                      <li
                        key={idx}
                        className="rounded border border-gray-200 bg-white px-2.5 py-1.5"
                      >
                        <span
                          className={`mr-1.5 font-semibold uppercase ${
                            c.status === 'supported' ? 'text-emerald-700' : 'text-amber-700'
                          }`}
                        >
                          [{c.status}]
                        </span>
                        <span>{c.claim}</span>
                        {c.issue ? <span className="text-slate-500"> — {c.issue}</span> : null}
                      </li>
                    ))}
                  </ul>
                )}
                {lastAttempt.semantic_judge_report.feedback ? (
                  <p className="mt-1 text-slate-600">
                    Judge note: {lastAttempt.semantic_judge_report.feedback}
                  </p>
                ) : null}
              </div>
            )}
          </div>
        )}
      </div>
    </article>
  );
}

