import mongoose, { Schema } from 'mongoose';

const SecurityWarningSchema = new Schema(
  {
    code: { type: String, required: true },
    severity: { type: String, enum: ['low', 'medium', 'high'], required: true },
    page_number: { type: Number, default: null },
    bbox: { type: [Number], default: undefined },
    reason: { type: String, required: true },
    quarantined_snippet: { type: String, default: '' },
  },
  { _id: false }
);

const StoredClauseSchema = new Schema(
  {
    clause_id: { type: String, required: true },
    heading: { type: String, default: null },
    redacted_text: { type: String, required: true },
    page_number: { type: Number, default: 1 },
    char_start: { type: Number, default: 0 },
    char_end: { type: Number, default: 0 },
    cross_references: { type: [String], default: [] },
  },
  { _id: false }
);

const DocumentSchema = new Schema(
  {
    document_name: { type: String, required: true },
    file_type: { type: String, enum: ['pdf', 'docx', 'txt'], default: 'pdf' },
    total_pages: { type: Number, default: 1 },
    total_clauses: { type: Number, required: true },
    security_warnings: { type: [SecurityWarningSchema], default: [] },
    pii_redaction_summary: { type: Map, of: Number, default: {} },
    zero_retention: { type: Boolean, default: false },
    clauses: { type: [StoredClauseSchema], default: [] },
  },
  { timestamps: { createdAt: 'created_at', updatedAt: 'updated_at' } }
);

/**
 * Enforces zero_retention invariant: when zero_retention is true, strips all clause text
 * and quarantined snippets so only anonymized metrics persist in MongoDB.
 */
export function buildDocumentRecordPayload(nlpResult, { zeroRetention = false } = {}) {
  const sanitizedWarnings = (nlpResult.security_warnings ?? []).map((w) => ({
    code: w.code,
    severity: w.severity,
    page_number: w.page_number ?? null,
    bbox: w.bbox ?? undefined,
    reason: w.reason ?? w.description ?? 'Security warning',
    quarantined_snippet: zeroRetention ? '' : w.quarantined_snippet ?? '',
  }));

  const clauses = zeroRetention
    ? []
    : (nlpResult.clauses ?? []).map((c) => ({
        clause_id: c.clause_id,
        heading: c.heading ?? null,
        redacted_text: c.redacted_text,
        page_number: c.page_number ?? 1,
        char_start: c.char_start ?? 0,
        char_end: c.char_end ?? 0,
        cross_references: c.cross_references ?? [],
      }));

  return {
    document_name: nlpResult.document_name,
    file_type: nlpResult.file_type ?? 'pdf',
    total_pages: nlpResult.total_pages ?? 1,
    total_clauses: nlpResult.total_clauses ?? (nlpResult.clauses?.length ?? 0),
    security_warnings: sanitizedWarnings,
    pii_redaction_summary: nlpResult.redaction_summary ?? {},
    zero_retention: Boolean(zeroRetention),
    clauses,
  };
}

DocumentSchema.pre('save', function enforceZeroRetention(next) {
  if (this.zero_retention) {
    this.clauses = [];
    this.security_warnings = (this.security_warnings ?? []).map((w) => ({
      ...w,
      quarantined_snippet: '',
    }));
  }
  next();
});

export const DocumentModel =
  mongoose.models.Document ?? mongoose.model('Document', DocumentSchema);

