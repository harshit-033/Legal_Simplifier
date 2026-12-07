import { Printer, RotateCcw } from 'lucide-react';
import type { ProcessResponse } from '../types';

interface SummaryHeaderProps {
  report: ProcessResponse;
  onReset: () => void;
}

export function SummaryHeader({ report, onReset }: SummaryHeaderProps) {
  const total = report.total_clauses || 0;
  const verifiedCount = report.results.filter((r) => r.final_status === 'verified').length;
  const unverifiedCount = total - verifiedCount;
  const verifiedPct = total > 0 ? Math.round((verifiedCount / total) * 100) : 0;
  const unverifiedPct = total > 0 ? Math.round((unverifiedCount / total) * 100) : 0;

  const totalRetries = report.results.reduce(
    (sum, r) => sum + Math.max(0, (r.attempts?.length ?? 1) - 1),
    0
  );
  const avgRetries = total > 0 ? (totalRetries / total).toFixed(2) : '0.00';

  const piiRedacted = Object.values(report.pii_redaction_summary ?? {}).reduce(
    (sum, n) => sum + n,
    0
  );
  const hiddenAlerts = report.security_warnings?.length ?? 0;

  const stats = [
    { label: 'Total Clauses', value: String(total) },
    { label: 'Verified %', value: `${verifiedPct}%`, tone: 'text-emerald-800' },
    { label: 'Unverified %', value: `${unverifiedPct}%`, tone: 'text-amber-800' },
    { label: 'Avg Retries', value: avgRetries },
    { label: 'PII Entities Redacted', value: String(piiRedacted) },
    {
      label: 'Hidden-Text Alerts',
      value: String(hiddenAlerts),
      tone: hiddenAlerts > 0 ? 'text-red-700' : 'text-slate-900',
    },
  ];

  return (
    <header className="no-print rounded-xl border border-gray-200 bg-white p-5 shadow-xs">
      <div className="flex flex-col gap-3 border-b border-gray-100 pb-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
            Verified Legal Audit Workspace
          </p>
          <h2 className="font-serif-editorial text-xl font-semibold text-slate-900">
            {report.document_name}
          </h2>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => window.print()}
            className="inline-flex items-center gap-2 rounded-lg border border-gray-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-800 hover:bg-slate-50"
          >
            <Printer className="h-3.5 w-3.5" />
            Print / Export PDF Report
          </button>
          <button
            type="button"
            onClick={onReset}
            className="inline-flex items-center gap-1.5 rounded-lg border border-gray-200 bg-slate-50 px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-100"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            New Document
          </button>
        </div>
      </div>

      <dl className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
        {stats.map((stat) => (
          <div
            key={stat.label}
            className="rounded-lg border border-gray-200 bg-slate-50/50 px-3 py-2.5"
          >
            <dt className="text-[11px] font-medium uppercase tracking-wide text-slate-500">
              {stat.label}
            </dt>
            <dd className={`mt-1 text-lg font-semibold ${stat.tone ?? 'text-slate-900'}`}>
              {stat.value}
            </dd>
          </div>
        ))}
      </dl>
    </header>
  );
}

