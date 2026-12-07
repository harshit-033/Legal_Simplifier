# Chapter 3: Proposed Methodology

## 3.1 Problem Formulation

### 3.1.1 Nature of the Data
Inputs consist of untrusted legal PDF and DOCX documents (and pasted contract text) containing hierarchical numbered clauses (`1.`, `1.1`, `Clause 4.2`, `(a)`), unnumbered Terms of Service paragraphs, structured fee/penalty tables, internal cross-references, Indian PII entities, and potential adversarial hidden-text spans.

### 3.1.2 Input Data Models

**Table 3.1 Fields of the Ingestion & Processing Input Data Models**

| Model / Endpoint | Field | Type & Constraints | Description |
| --- | --- | --- | --- |
| `POST /parse` (`nlp-service`) | `file` | Binary multipart (PDF/DOCX, `<= 10 MB`) | Verified via magic bytes (`%PDF-`, ZIP `word/document.xml`); encrypted/corrupt files rejected with HTTP `422` |
| `POST /process/text` (`nlp-service`) | `document_name`, `text` | String (`<= 10 MB` UTF-8) | Plain-text legal input for direct clause paste workflows |
| `POST /api/documents/upload` (`server`) | `file` / `text`, `zero_retention` | Multipart or JSON, Boolean | Ingests document and toggles zero-retention persistence |
| `POST /api/documents/:id/process` (`server`) | `mode`, `include_hinglish`, `rehydrate` | Enum (`plain` \| `verify_only` \| `full`), Boolean, Boolean | Controls verification strategy, Hinglish output, and display-only PII re-hydration |

### 3.1.3 Output Data Models

**Table 3.2 Fields of the Clause Verification & Persistence Output Data Models**

| Model | Field | Type | Description |
| --- | --- | --- | --- |
| `ParseResponse` (`nlp-service`) | `security_warnings[]` | Array of `SecurityWarning` | Page number, bbox, severity, code, reason, and quarantined snippet |
| `ParseResponse` (`nlp-service`) | `redaction_summary`, `token_map` | Map\<String, Int\>, Map\<String, String\> | Entity counts by PII type and request-scoped placeholder map |
| `ParseResponse` (`nlp-service`) | `tables[]`, `clauses[]` | `ParsedTable[]`, `ClauseItem[]` | Structured table rows/Markdown and clauses with `cross_references[]` |
| `ClauseRun` (`server`) | `attempts[]` | Array of `AttemptTrace` | Generator JSON, Stage 1 report, Stage 2 judge report, feedback sent |
| `ClauseRun` (`server`) | `final_status`, `final_english`, `final_hinglish`, `hinglish_check_passed`, `latency_ms`, `total_llm_calls` | Enum (`verified` \| `unverified`), String/Null, Boolean/Null, Number | Final verified/withheld outputs and execution cost telemetry |

---

## 3.2 System Analysis & Design

### 3.2.1 Overall Architecture
The application follows a strict separation of concerns across three runtime tiers (`client/` on `:5173`, `server/` on `:4000`, `nlp-service/` on `:8000`) backed by MongoDB and external LLM APIs, plus an offline/online `eval/` harness.

**Figure 3.1 Four-Tier Monorepo Architecture and Request Flow**
1. Browser (`client/`) uploads a PDF/DOCX to Express (`server/`).
2. Express forwards raw bytes to FastAPI (`nlp-service/` `POST /parse`) for validation, hidden-text quarantine, table-aware parsing, clause splitting, and PII redaction.
3. Express stores anonymized metadata (and redacted clauses only when `zero_retention: false`) and returns the Pre-Analysis Security & PII Summary to the UI.
4. When processing starts, Express orchestrates span-grounded generation (`GEN_*`), Stage 1 deterministic verification, Stage 2 cross-model semantic judging (`JUDGE_*`), up to 3 correction retries, and optional Roman-script Hinglish conversion.

### 3.2.2 Module Description

**Table 3.3 Modules of `nlp-service/`, `server/`, and `client/`**

| Service | Module | Responsibility |
| --- | --- | --- |
| `nlp-service` | `app/validators.py` | 10 MB limit, magic-byte MIME verification, encrypted/malformed `422` rejection |
| `nlp-service` | `app/security_scanner.py` | PyMuPDF span checks (`alpha <= 13`, white-on-white/bg match, `< 4pt` microtext, off-page bbox with `INFINITE_RECT`), metadata & DOCX `w:vanish` checks, subtle inline directive quarantine |
| `nlp-service` | `app/parser.py` | Reading-order PDF (`find_tables()`) and DOCX (`w:p`/`w:tbl`) parsing into Markdown/JSON rows |
| `nlp-service` | `app/clause_splitter.py` | Hierarchical numbering (`1.`, `1.1`, `Clause 4.2`, `(a)`), ToS chunk fallback, `cross_references[]` |
| `nlp-service` | `app/pii_redactor.py` | Deterministic masking for Email, PAN, IFSC, Bank Account, Aadhaar, Phone, Person, Address |
| `server` | `src/middleware/security.js` | Helmet CSP headers, strict Origin/CORS enforcement, `express-rate-limit` |
| `server` | `src/services/llmAdapter.js` | Unified JSON-mode adapter for `openai`, `gemini`, and `openai_compatible` with timeout & 1 retry on `429`/`5xx` |
| `server` | `src/services/generator.js` | Cross-reference span resolution + `<UNTRUSTED_DOCUMENT_DATA>` prompt isolation |
| `server` | `src/services/verifier.js` | Stage 1 deterministic gate + Stage 2 cross-model atomic-claim semantic judge |
| `server` | `src/services/pipeline.js` | `processClause()` supporting `plain`, `verify_only`, and `full` (max 3 retries + honest abstention) |
| `server` | `src/services/hinglish.js` | Post-verification Roman-script Hinglish translation + numeric/date/ID invariant guard |
| `server` | `src/models/Document.js`, `ClauseRun.js` | Mongoose schemas enforcing `zero_retention` stripping and full attempt audit logs |
| `client` | `src/components/*` | `UploadPanel`, `SummaryHeader`, `OriginalClausesPanel`, `ClauseAnalysisCard`, `SemanticBadge`, `PrintReportView` |

### 3.2.3 API Endpoints

**Table 3.4 Backend & Microservice API Endpoints**

| Service | Method & Path | Purpose |
| --- | --- | --- |
| `nlp-service` | `GET /health` | Microservice liveness check |
| `nlp-service` | `POST /parse` | Validate, scan, parse, split, and redact uploaded PDF/DOCX |
| `nlp-service` | `POST /process/text` | Scan, split, and redact pasted plain text |
| `server` | `GET /api/health` | Server status, configured generator/judge models, MongoDB state |
| `server` | `POST /api/documents/upload` | Ingest file/text via `nlp-service`, apply `zero_retention` policy |
| `server` | `POST /api/documents/:id/process` | Run `plain` / `verify_only` / `full` clause pipeline and save `ClauseRun` traces |
| `server` | `GET /api/documents/:id` | Retrieve document metadata, retained clauses, and `ClauseRun` traces |
| `server` | `DELETE /api/documents/:id` | Purge document, `ClauseRun` traces, and ephemeral memory cache |

### 3.2.4 Overall Design and User Flow
**Figure 3.2** illustrates the upload screen and Pre-Analysis Security & PII Summary drawer, displaying masked token counts and quarantined hidden-text alerts prior to external LLM invocation. **Figure 3.3** illustrates the split-screen workspace pairing original redacted clauses on the left (with smooth-scrolling `<mark>` substring highlighting) against verified/unverified cards, English/Hinglish toggles, expandable Verification Audit Trails, and A4 print export on the right.

### 3.2.5 Data Flow Diagrams (Figure 3.4)
- **Level-0 DFD:** `User` → `[PDF/DOCX Upload + Privacy Toggles]` → `Legal Document Simplifier System` → `[Pre-Analysis Security Summary + Verified/Unverified Clause Workspace + A4 Audit Report]` → `User`, interacting externally only with `LLM APIs` using PII-redacted spans and internally with `MongoDB` (metadata / optional retention).
- **Level-1 DFD:**
  - *Process 1.0 (Intake & Validation):* Checks `<= 10 MB`, magic bytes, and decryptability (`validators.py`).
  - *Process 2.0 (Adversarial Quarantine & Parsing):* Scans spans/XML/directives (`security_scanner.py`) and extracts reading-order prose + structured tables (`parser.py`).
  - *Process 3.0 (Segmentation & PII Tokenization):* Splits clauses + `cross_references[]` (`clause_splitter.py`) and masks Indian PII into `token_map` (`pii_redactor.py`).
  - *Process 4.0 (Span-Grounded Generation & Hybrid Verification):* Resolves referenced spans (`generator.js`), executes Stage 1 & Stage 2 checks (`verifier.js`), iterates up to 3 retries (`pipeline.js`), and runs `hinglish.js` on `verified` outputs.

---

## 3.3 Proposed Work

### 3.3.1 Stage 1 Deterministic Verification Gate

**Table 3.5 Deterministic Stage 1 Verification Rules and Failure Diagnostics**

| Check | Invariant Enforced | Diagnostic Returned on Failure |
| --- | --- | --- |
| Clause ID Validity | `cited_clause_ids` non-empty and all IDs exist in `docClauses` | `Invalid cited_clause_id "<id>": does not exist in document index.` |
| Verbatim Quote Match | Whitespace-normalized `quote` is non-empty contiguous substring of cited clause | `Verbatim quote for "<id>" is not an exact contiguous substring of the clause.` |
| Numeric / Duration / Currency / Date | Every quantity in `explanation` exists in cited clauses; quoted quantities preserved | `Duration mismatch` / `Currency amount mismatch` / `Numeric value mismatch` |
| Negation & Prohibition Polarity | Prohibitions (`shall not`, `must not`, `cannot`, etc.) and negations preserved without flips | `Negation polarity flip: ...` |

### 3.3.2 Stage 2 Cross-Model Semantic Judge
Executed only when Stage 1 passes, Stage 2 sends ONLY the cited clause span(s) and candidate explanation inside `<UNTRUSTED_VERIFICATION_PAYLOAD>` to an independent `JUDGE_*` model family. The judge decomposes the explanation into atomic claims (`supported` / `unsupported`) and passes only when `verdict === "supported"` with zero failed claims.

### 3.3.3 Bounded Self-Correction & Honest Abstention
When Stage 1 or Stage 2 fails in `full` mode, exact failure diagnostics are compiled into `retry_correction` feedback and passed back to the generator for up to `3` retries (`4` total attempts). Exhausting all `4` attempts sets `final_status = "unverified"` and `final_english = null`, ensuring unverified drafts are never presented as trustworthy.

### 3.3.4 Post-Verification Hinglish Guard
On `verified` clauses, `hinglish.js` translates `final_english` to Roman-script Hinglish, rejecting Devanagari script (`[\u0900-\u097F]`) and confirming every number, currency amount, date, and cited clause ID survives verbatim (1 retry on drift, else `final_hinglish = null`).

### 3.3.5 Zero-Retention & Web Hardening
Under `zero_retention: true`, `Document.js` persists only anonymized counts (`clauses: []`, `quarantined_snippet: ""`), holding clauses in RAM only during active processing and purging them on `DELETE`. The frontend renders all AI strings strictly as React text nodes without `dangerouslySetInnerHTML`.

### 3.3.6 Key Design Insights
1. Deterministic code checks eliminate entire classes of numeric, citation, and quote fabrication at zero LLM cost before invoking a semantic judge.
2. Separating generator (`openai_compatible` / OpenAI) and judge (`gemini`) model families reduces correlated blind spots.
3. Isolating untrusted clauses in JSON payloads paired with pre-parser span quarantine provides defense-in-depth against both hidden and visible prompt injections.

