export interface SecurityWarning {
  code: string;
  severity: 'low' | 'medium' | 'high';
  page_number?: number | null;
  bbox?: number[] | null;
  reason?: string;
  description?: string;
  quarantined_snippet?: string;
}

export interface IngestedClause {
  clause_id: string;
  heading?: string | null;
  masked_text: string;
  redacted_text: string;
  page_number: number;
  char_start: number;
  char_end: number;
  cross_references: string[];
}

export interface UploadResponse {
  document_id: string;
  document_name: string;
  file_type: 'pdf' | 'docx' | 'txt';
  total_pages: number;
  total_clauses: number;
  zero_retention: boolean;
  security_warnings: SecurityWarning[];
  pii_redaction_summary: Record<string, number>;
  clauses: IngestedClause[];
}

export interface VerbatimQuote {
  clause_id: string;
  quote: string;
}

export interface SemanticClaim {
  claim: string;
  status: 'supported' | 'unsupported';
  issue?: string;
}

export interface AttemptTrace {
  attempt_number: number;
  generator_output?: {
    explanation: string;
    cited_clause_ids: string[];
    verbatim_quotes: VerbatimQuote[];
  } | null;
  deterministic_report?: {
    passed: boolean;
    failures: string[];
  } | null;
  semantic_judge_report?: {
    passed: boolean;
    verdict: 'supported' | 'partly_supported' | 'unsupported';
    claims: SemanticClaim[];
    feedback: string;
  } | null;
  feedback_sent?: string;
}

export interface ClauseProcessResult {
  clause_id: string;
  heading?: string | null;
  page_number: number;
  cross_references: string[];
  display_text: string;
  config_mode: 'plain' | 'verify_only' | 'full';
  attempts: AttemptTrace[];
  final_status: 'verified' | 'unverified';
  final_english: string | null;
  final_hinglish: string | null;
  hinglish_check_passed: boolean | null;
  latency_ms: number;
  total_llm_calls: number;
}

export interface ProcessResponse {
  document_id: string;
  document_name: string;
  mode: 'plain' | 'verify_only' | 'full';
  total_clauses: number;
  security_warnings: SecurityWarning[];
  pii_redaction_summary: Record<string, number>;
  results: ClauseProcessResult[];
}
