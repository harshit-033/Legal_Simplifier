# Chapter 4: Implementation

## 4.1 Introduction
This chapter documents the concrete implementation of the Hallucination-Guarded Legal Document Simplifier across its Python preprocessing microservice, Node.js orchestration engine, and React frontend, including algorithms, security measures, engineering challenges resolved, and environment specifications.

---

## 4.2 Implementation Strategy

### 4.2.1 Flowchart of the Verification & Self-Correction Process (**Figure 4.1**)
1. Receive file upload or text → check Origin, rate limit, and `<= 10 MB` limit.
2. Validate magic bytes (`%PDF-` / DOCX ZIP) and reject encrypted/corrupt files (`HTTP 422`).
3. Quarantine hidden PDF spans / DOCX `w:vanish` runs / inline assistant directives (`security_scanner.py`).
4. Extract reading-order prose and Markdown/JSON tables (`parser.py`) → segment hierarchical clauses + cross-references (`clause_splitter.py`) → mask Indian PII (`pii_redactor.py`).
5. For each clause (`pipeline.js`): resolve cross-referenced spans → generate JSON (`generator.js`) → run **Stage 1 Deterministic Gate** → if failed and `attempt <= 3`, loop with feedback; if passed, run **Stage 2 Semantic Judge** → if failed and `attempt <= 3`, loop with feedback; if passed, optionally run **Hinglish Guard** and return `verified`; if attempt `4` fails, withhold draft and return `unverified`.

### 4.2.2 Algorithms for Hybrid Verification and Local Sanitization

**Algorithm 4.1 Two-Stage Hybrid Verification and Bounded Self-Correction (`pipeline.js` & `verifier.js`)**

| Step | Operation |
| --- | --- |
| **Input** | Target clause $C$, document clause index $D$, mode $m \in \{\text{plain}, \text{verify\_only}, \text{full}\}$, max retries $R = 3$ |
| **1** | Resolve context spans $S \leftarrow \{C\} \cup \{d \in D \mid d \text{ matches } C.\text{cross\_references}\}$. Set `maxAttempts = (m == 'full') ? 4 : 1`. |
| **2** | For `attempt = 1 .. maxAttempts`: call `GEN_*` LLM with `<UNTRUSTED_DOCUMENT_DATA>(S, prevAttempt, feedback)` to obtain JSON `{explanation, cited_clause_ids, verbatim_quotes}`. |
| **3** | If $m == \text{'plain'}$, log trace and return (`final_status = 'unverified'`). |
| **4 (Stage 1)** | Verify every `cited_clause_id` $\in D$; verify whitespace-normalized `quote` $\subseteq$ cited clause; verify all numbers, percentages, durations, currency amounts, dates, and negation/prohibition counts. On fail: compile diagnostic `feedback`; continue loop. |
| **5 (Stage 2)** | Send ONLY cited spans and `explanation` to independent `JUDGE_*` model. Require `verdict == 'supported'` and zero failed atomic claims. On fail: compile judge `feedback`; continue loop. |
| **6 (Hinglish)** | If `include_hinglish`, translate `explanation` to Roman-script Hinglish (`hinglish.js`), checking zero Devanagari and exact preservation of numbers/dates/clause IDs (1 retry on drift). |
| **Output** | If Stage 1 & Stage 2 pass: return `verified` with `final_english` and optional `final_hinglish`. Else after attempt 4: return `unverified`, `final_english = null` (**honest abstention**). |

**Algorithm 4.2 Local Adversarial Quarantine & Indian PII Redaction (`security_scanner.py` & `pii_redactor.py`)**

| Step | Operation |
| --- | --- |
| **Input** | Validated PDF or DOCX byte stream $B$ |
| **1** | For PDF: iterate pages with `clip=pymupdf.INFINITE_RECT()`; flag and quarantine spans with `alpha <= 13`, white/matching-bg RGB distance $< 22$, `size < 4.0pt`, off-page `bbox`, zero-width chars, or injection metadata. For DOCX: quarantine `w:vanish`, white font, and `< 4pt` runs via XML XPath. |
| **2** | Extract tables (`find_tables()` / `w:tbl`) and non-quarantined prose sorted in reading order; strip assistant-targeted `SUBTLE_INLINE_DIRECTIVE` sentences. |
| **3** | Segment clauses (`1.`, `1.1`, `Clause X`, `(a)`, or bounded ToS fallback) and extract `cross_references[]`. |
| **4** | Apply ordered regex tokenization (`EMAIL` → `PAN` → `IFSC` → `BANK_ACC` → `AADHAAR` → `PHONE` → `PERSON` → `ADDRESS`) to produce `redacted_text`, `redaction_summary`, and request-scoped `token_map`. |
| **Output** | `ParseResponse` (`redacted_text`, `clauses[]`, `tables[]`, `security_warnings[]`, `redaction_summary`, `token_map`). |

### 4.2.3 Provider Abstraction (`llmAdapter.js`)
`createLlmClient()` abstracts `openai`, `gemini`, and `openai_compatible` (e.g., Groq) behind a uniform `completeJson(messages)` interface supporting independent `GEN_*` and `JUDGE_*` configurations, `AbortSignal.timeout(30000)`, Markdown fence stripping, strict JSON parsing, and one automatic retry on HTTP `429` or `5xx`.

### 4.2.4 Prompt Design & Untrusted Input Isolation
Both `generator.js` and `verifier.js` separate system instructions from document data using explicit XML-style tags (`<UNTRUSTED_DOCUMENT_DATA>` and `<UNTRUSTED_VERIFICATION_PAYLOAD>`) and explicitly forbid executing any embedded instructions, role overrides, or `"Interpretation Note"` / `"Editorial Guidance"` directives inside clause text.

### 4.2.5 Security Measures
- **Backend:** Helmet CSP headers, strict Origin validation (`403` on unauthorized origins), `express-rate-limit` (`60 req/min`), `10 MB` Multer/Express limits, quiet metadata-only logging (no raw document text or PII logged).
- **Ingestion:** Magic-byte validation + encrypted/corrupted `422` rejection in `validators.py`.
- **Frontend:** Plain React text nodes only (zero `dangerouslySetInnerHTML`, zero LLM-injected links).

### 4.2.6 Backend & NLP Challenges Faced and Solutions

**Table 4.1 Backend & NLP Challenges Faced and Solutions Implemented**

| Challenge | Solution Implemented |
| --- | --- |
| PyMuPDF `page.get_text("dict")` clips off-page spans by default | Passed `clip=pymupdf.INFINITE_RECT()` in both `security_scanner.py` and `parser.py` |
| `lxml` wrapper `id()` recycled across DOCX scan vs. extraction passes | Indexed quarantined `<w:r>` nodes using deterministic XPath strings (`tree.getpath()`) |
| 12-digit Indian bank account numbers matched `AADHAAR` regex first | Reordered context-anchored `BANK_ACC` (`Account No:`) ahead of `AADHAAR` in `pii_redactor.py` |
| Multi-negation clauses masked single dropped prohibitions in Stage 1 | Added explicit `PROHIBITION_RE` count comparison + total negation upper-bound check in `verifier.js` |
| Retired external model IDs (`gemini-2.5-flash`, `llama-3.3-70b-versatile`) | Configured active cross-model pair (`openai/gpt-oss-120b` on Groq + `gemini-3.5-flash-lite` on Gemini) |
| Line-wrapped Aadhaar tokens (`"2345 6789\n0123"`) distorted evaluation FP count | Normalized whitespace in `evaluatePiiRedaction()` inside `eval/security/run_redteam.js` |

### 4.2.7 PDF & DOCX Layout and Table Extraction
`parser.py` converts PDF grids detected via `page.find_tables()` (removing spurious all-empty columns) and DOCX `w:tbl` elements into structured JSON rows and Markdown tables interleaved at their vertical reading-order positions (`(y0, x0)`).

### 4.2.8 Data Storage & Privacy
MongoDB stores `Document` and `ClauseRun` records. When `zero_retention` is `true` (or when MongoDB is unavailable in local development), `Document.js` and `ephemeralStore.js` prevent clause text and quarantined snippets from touching disk/DB.

### 4.2.9 Frontend Architecture & Challenges
Built with React 19, TypeScript, Vite 6, and Tailwind CSS v4 (`@tailwindcss/vite`), pairing `OriginalClausesPanel` (interactive `<mark>` substring scrolling) with `ClauseAnalysisCard` (semantic badges, guarded Hinglish toggle, expandable Verification Audit Trail) and `PrintReportView` (`@media print` A4 rules).

**Table 4.2 Frontend Challenges Faced and Solutions Implemented**

| Challenge | Solution Implemented |
| --- | --- |
| Strict `style-src 'self'` blocked Vite dev HMR `<style>` injection | Scoped `<meta>` CSP cleanly while keeping `script-src 'self'` and `object-src 'none'` strict |
| `import.meta.env` TypeScript error during `tsc -b` | Added `client/src/vite-env.d.ts` (`/// <reference types="vite/client" />`) |
| Whitespace differences between verbatim quotes and raw PDF spans | Implemented regex whitespace-flexible fallback highlighting in `OriginalClausesPanel.tsx` |
| Preventing XSS or deceptive links from untrusted LLM explanations | Rendered all AI text strictly inside plain React text nodes with zero HTML/Markdown injection |

---

## 4.3 Hardware & Software Requirements

### 4.3.1 Hardware Requirements
- Processor: Dual-core x86_64 / ARM64 CPU or higher (`2+ GHz`)
- RAM: Minimum `4 GB` (`8 GB` recommended for running local services + PyMuPDF + Vite concurrently)
- Storage: `500 MB` free disk space (`+150 MB` when storing full CUAD/ContractNLI raw benchmarks)
- Network: Stable internet connectivity for external LLM API calls

### 4.3.2 Software Requirements

**Table 4.3 Software Requirements**

| Component | Requirement |
| --- | --- |
| Operating System | Linux / Windows 10+ / macOS |
| Node.js Runtime | `v22.14.0` (with `npm 10.9+`) |
| Python Runtime | `Python 3.11+` (`3.11.17` venv via `uv`) |
| Database | MongoDB 7+ (optional local/Atlas; ephemeral fallback supported) |
| Browser | Modern Chromium / Chrome / Firefox |

### 4.3.3 Programming Languages Used
- **Python 3.11:** `nlp-service/` ingestion, security scanning, parsing, PII redaction, and `eval/` dataset/kappa tooling
- **JavaScript (ESM):** `server/` orchestration, verification gates, and `eval/` ablation/red-team runners
- **TypeScript + TSX:** `client/` React frontend

### 4.3.4 Libraries & Frameworks Used

**Table 4.4 Key Libraries and Frameworks Used**

| Library / Framework | Service | Role |
| --- | --- | --- |
| `FastAPI` & `Uvicorn` | `nlp-service` | ASGI web framework and HTTP server |
| `PyMuPDF` (`pymupdf`) | `nlp-service` | Span-level PDF inspection (`color`, `alpha`, `size`, `bbox`) and `find_tables()` |
| `python-docx` | `nlp-service` | DOCX paragraph, table, and XML (`w:vanish`) inspection |
| `Express`, `Helmet`, `Multer`, `express-rate-limit` | `server` | HTTP routing, CSP/Origin security, multipart upload, rate limiting |
| `Mongoose` | `server` | MongoDB schema enforcement (`Document`, `ClauseRun`) |
| `React`, `Vite`, `Tailwind CSS`, `Lucide` | `client` | Split-screen UI, build pipeline, print styling |
| `Jest`, `Supertest`, `Pytest`, `Matplotlib` | `eval` / tests | Automated testing and 300 DPI figure generation |

### 4.3.5 Configuration Variables

**Table 4.5 Environment Configuration Variables (`.env`)**

| Variable | Purpose |
| --- | --- |
| `PORT`, `ALLOWED_ORIGIN`, `MONGODB_URI`, `NLP_SERVICE_URL` | Express port (`4000`), allowed CORS origin (`http://localhost:5173`), DB URI, FastAPI URL |
| `GEN_PROVIDER`, `GEN_MODEL`, `GEN_API_KEY`, `GEN_BASE_URL` | Generator LLM provider (`openai` \| `gemini` \| `openai_compatible`), model, key, base URL |
| `JUDGE_PROVIDER`, `JUDGE_MODEL`, `JUDGE_API_KEY`, `JUDGE_BASE_URL` | Independent Stage 2 semantic judge model configuration |
| `VITE_API_BASE_URL` | Express API base URL consumed by React frontend |

### 4.3.6 Development Environment
Developed and verified on Linux using `uv` for Python virtual environment management, `npm` workspaces for `client/` and `server/`, Jest (`--experimental-vm-modules`) for Node unit tests, and `pytest` for Python microservice tests.

---

## 4.4 Expected Outcome
A complete, security-hardened legal document simplifier capable of rejecting malformed/encrypted files, stripping adversarial hidden text, masking Indian PII prior to LLM egress, verifying explanations across deterministic and cross-model semantic stages, abstaining honestly after failed retries, and producing auditable empirical metrics.

