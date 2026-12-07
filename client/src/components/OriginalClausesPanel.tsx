import { useEffect, useRef } from 'react';
import type { ClauseProcessResult } from '../types';

export interface ActiveSpanTarget {
  clauseId: string;
  quote: string;
}

interface OriginalClausesPanelProps {
  clauses: ClauseProcessResult[];
  activeTarget: ActiveSpanTarget | null;
}

function HighlightedSubstring({
  text,
  quote,
  isActiveClause,
}: {
  text: string;
  quote: string;
  isActiveClause: boolean;
}) {
  if (!quote) {
    return <p className="whitespace-pre-wrap text-sm leading-relaxed text-slate-700">{text}</p>;
  }

  // Exact match first, fallback to whitespace-flexible match
  let matchIndex = text.indexOf(quote);
  let matchLength = quote.length;

  if (matchIndex === -1) {
    const escaped = quote
      .trim()
      .replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
      .replace(/\s+/g, '\\s+')
      .replace(/['\u2018\u2019]/g, "['\\u2018\\u2019]")
      .replace(/["\u201C\u201D]/g, '["\\u201C\\u201D]')
      .replace(/[-\u2010-\u2014]/g, '[-\\u2010-\\u2014]');
    if (escaped) {
      const regex = new RegExp(escaped);
      const m = regex.exec(text);
      if (m) {
        matchIndex = m.index;
        matchLength = m[0].length;
      }
    }
  }

  if (matchIndex === -1) {
    return <p className="whitespace-pre-wrap text-sm leading-relaxed text-slate-700">{text}</p>;
  }

  const before = text.slice(0, matchIndex);
  const matched = text.slice(matchIndex, matchIndex + matchLength);
  const after = text.slice(matchIndex + matchLength);

  return (
    <p className="whitespace-pre-wrap text-sm leading-relaxed text-slate-700">
      {before}
      <mark
        className={`rounded px-1 py-0.5 text-slate-900 transition-colors ${
          isActiveClause ? 'bg-amber-200 ring-2 ring-amber-400' : 'bg-amber-100'
        }`}
      >
        {matched}
      </mark>
      {after}
    </p>
  );
}

export function OriginalClausesPanel({ clauses, activeTarget }: OriginalClausesPanelProps) {
  const itemRefs = useRef<Record<string, HTMLElement | null>>({});

  useEffect(() => {
    if (!activeTarget?.clauseId) return;
    const targetEl = itemRefs.current[activeTarget.clauseId];
    if (targetEl) {
      targetEl.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
  }, [activeTarget]);

  return (
    <section className="rounded-xl border border-gray-200 bg-white">
      <div className="border-b border-gray-200 px-5 py-3.5">
        <h3 className="font-serif-editorial text-base font-semibold text-slate-900">
          Original Document Clauses
        </h3>
        <p className="text-xs text-slate-500">
          Redacted source text. Click any cited quote or cross-reference on the right to locate.
        </p>
      </div>

      <div className="max-h-[72vh] divide-y divide-gray-200 overflow-y-auto">
        {clauses.map((clause) => {
          const isTarget = activeTarget?.clauseId === clause.clause_id;
          const lastAttempt = clause.attempts?.[clause.attempts.length - 1];
          const defaultQuote =
            clause.final_status === 'verified'
              ? lastAttempt?.generator_output?.verbatim_quotes?.find(
                  (q) => q.clause_id === clause.clause_id
                )?.quote ?? ''
              : '';
          const quoteToHighlight = isTarget && activeTarget.quote ? activeTarget.quote : defaultQuote;

          return (
            <article
              key={clause.clause_id}
              id={`clause-${clause.clause_id}`}
              ref={(el) => {
                itemRefs.current[clause.clause_id] = el;
              }}
              className={`p-5 transition-colors ${
                isTarget ? 'bg-amber-50/40 ring-1 ring-inset ring-amber-300' : 'bg-white'
              }`}
            >
              <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="rounded border border-gray-200 bg-slate-50 px-2 py-0.5 font-mono text-xs font-semibold text-slate-800">
                    {clause.clause_id}
                  </span>
                  {clause.heading ? (
                    <span className="text-sm font-semibold text-slate-900">{clause.heading}</span>
                  ) : null}
                </div>
                <span className="text-xs font-medium text-slate-500">
                  Page {clause.page_number || 1}
                </span>
              </div>

              <HighlightedSubstring
                text={clause.display_text}
                quote={quoteToHighlight}
                isActiveClause={isTarget}
              />

              {clause.cross_references?.length > 0 && (
                <div className="mt-3 flex flex-wrap items-center gap-1.5">
                  <span className="text-[11px] font-medium text-slate-400">Cross-refs:</span>
                  {clause.cross_references.map((ref) => (
                    <span
                      key={ref}
                      className="rounded border border-gray-200 bg-slate-50 px-2 py-0.5 text-[11px] text-slate-600"
                    >
                      {ref}
                    </span>
                  ))}
                </div>
              )}
            </article>
          );
        })}
      </div>
    </section>
  );
}

