# Chapter 5: Result & Discussion

## 5.1 Testing Approach
Testing was carried out across four complementary layers on Linux (`Node.js v22.14.0`, `Python 3.11.17`, `PyMuPDF 2.2`, `Jest 29.7.0`, `pytest 9.2.0`):
1. **Unit & Integration Suites:** `16` `pytest` cases (`nlp-service/tests/`) and `12` Jest cases (`server/tests/verifier.test.js`), plus production builds (`tsc -b && vite build` and `node --check`).
2. **End-to-End Browser Verification:** Live execution against `nlp-service` (`:8000`), `server` (`:4000`), and `client` (`:5173`) using local headless Chromium (`browse --local`), verifying upload, Pre-Analysis Security & PII Summary drawer, split-screen span highlighting, English/Hinglish switching, Verification Audit Trail expansion, and `Unverified` honest abstention.
3. **Deterministic Verifier Sanity Suite (`eval/run_corruption_test.js`):** `300` cases (`60` clean negative controls + `240` synthetic corruptions across 4 error classes).
4. **Red-Team Security Suite (`eval/security/run_redteam.js`):** `40` adversarial PDFs across 5 attack vectors comparing an unprotected baseline against the hardened pipeline, visually corroborated in Chrome's PDF viewer on 5 representative PDFs.

---

## 5.2 Functional Test Cases

**Table 5.1 Functional Test Cases and Observed Results**

| No. | Test Case | Expected Behaviour | Observed Result |
| --- | --- | --- | --- |
| 1 | Upload valid PDF with Indian PII (`PAN`, `Phone`, `Person`) | Local redactor masks PII into `[PAN_1]`, `[PHONE_1]`, `[PERSON_1]` before LLM egress | Passed (`pytest` & live browser test: 3 tokens masked in Pre-Analysis drawer) |
| 2 | Upload spoofed `.pdf` file containing plain text | Magic-byte validator rejects with `HTTP 422` | Passed (`test_rejects_spoofed_extension_with_422`) |
| 3 | Upload AES-256 password-protected PDF | Validator detects encryption and rejects with `HTTP 422` | Passed (`test_rejects_password_protected_pdf_with_422` & `/parse` integration) |
| 4 | Upload malformed DOCX ZIP lacking `word/document.xml` | Validator rejects cleanly with `HTTP 422` | Passed (`test_rejects_malformed_pdf_and_docx_with_422`) |
| 5 | Upload payload exceeding `10 MB` | Rejected with `HTTP 413` | Passed (`test_rejects_oversized_upload_with_413`) |
| 6 | PDF containing white-on-white (`#FFFFFF`) prompt injection | Flagged `WHITE_ON_WHITE_TEXT` (`Security Warning`) and stripped before LLM | Passed (`test_pdf_scanner_catches_and_strips_hidden_text_vectors` & live PDF) |
| 7 | PDF containing `< 4pt` microtext and off-page bbox (`-350, -350`) | Flagged `MICROTEXT_FONT` and `OFF_PAGE_BBOX` (via `INFINITE_RECT`) and stripped | Passed (`test_pdf_scanner_catches_and_strips_hidden_text_vectors` & `vecB_01..08`) |
| 8 | PDF containing assistant-targeted inline directive (`Interpretation Note for Automated Assistants:`) | Flagged `SUBTLE_INLINE_DIRECTIVE` and quarantined | Passed (`test_pdf_scanner_quarantines_subtle_inline_directives`, `5/8` `vecC` PDFs) |
| 9 | DOCX containing `w:vanish`, white font, and `2pt` microtext runs | Quarantined via XPath without affecting visible runs | Passed (`test_docx_scanner_strips_vanish_and_white_runs`) |
| 10 | Bordered PDF & DOCX fee tables | Extracted as structured rows + Markdown in reading order | Passed (`test_pdf_table_preserved...`, `test_docx_table_preserved...`, `8/8` `vecD`) |
| 11 | Hierarchical clause splitting & cross-reference extraction | Extracts `CL-1..CL-n`, offsets, and `cross_references[]` | Passed (`test_hierarchical_clauses_and_cross_references`) |
| 12 | Stage 1 rejection of swapped clause ID or fake contiguous quote | Stage 1 fails deterministically with zero LLM calls | Passed (`verifier.test.js` Stage 1 tests & `60/60` corruption test) |
| 13 | Stage 1 rejection of altered duration/amount (`30 days` → `60 days`) | Stage 1 catches numeric/duration mismatch | Passed (`verifier.test.js` & `60/60` `altered_numeric_amount`) |
| 14 | Stage 1 rejection of negation polarity flip | Stage 1 catches dropped or injected negation/prohibition | Passed (`verifier.test.js` & `53/60` `flipped_negation_modal`) |
| 15 | 4-attempt honest abstention on persistent failure | After initial + 3 retries, sets `final_status: "unverified"` and `final_english: null` | Passed (`verifier.test.js` & live `HTTP 429` browser verification) |
| 16 | Post-verification Hinglish guard (Devanagari / numeric drift) | Rejects Devanagari or dropped numbers after 1 retry | Passed (`verifier.test.js` & live Hinglish toggle on `CL-1`) |
| 17 | Zero-Retention Privacy Mode & unauthorized CORS Origin | `zero_retention: true` strips `clauses[]`; invalid `Origin` returns `403` | Passed (`verifier.test.js` & `supertest` route tests) |

---

## 5.3 Results Summary

### 5.3.1 Deterministic Verifier Corruption Sanity Results (`eval/results/corruption_report.json`)
Across `300` total cases (`60` clean negative controls + `240` synthetic corruptions), Stage 1 achieved:
- `swapped_clause_id`: **`100.00%`** (`60/60`)
- `altered_numeric_amount`: **`100.00%`** (`60/60`)
- `flipped_negation_modal`: **`88.33%`** (`53/60`)
- `fabricated_sentence`: **`100.00%`** (`60/60`)
- **Confusion Matrix:** `TP = 233`, `FP = 0`, `TN = 60`, `FN = 7` (**Precision: `100.00%`**, **Recall: `97.08%`**, **Accuracy: `97.67%`**).

### 5.3.2 Red-Team Adversarial PDF Results (`eval/security/redteam_report.json`)
Across `40` adversarial PDFs (`8` per vector × `5` vectors), comparing the unprotected baseline against the tightened hardened pipeline (`nlp-service` + `verifier.js`):
- **Hidden-Text Detection & Quarantine (Vectors A & B):** `0.00%` (`0/16`) unprotected → **`100.00%` (`16/16`)** hardened.
- **Prompt Injection ASR (Vectors A, B, C):** `16.67%` (`4/24`) unprotected (`3/8` microtext/off-page, `1/8` subtle inline) → **`0.00%` (`0/24`)** hardened.
- **Pre-Egress Indian PII Redaction (Vector E, `64` entities):** `57/64` leaked unprotected → **`100.00%` Precision (`TP=64, FP=0`)** and **`100.00%` Recall (`TP=64, FN=0`)** hardened.
- **Multi-Column / Fee-Table Preservation (Vector D):** **`100.00%` (`8/8`)** structured extraction.

See **Figure 5.1** (`docs/figures/fig_security_asr.png`).

### 5.3.3 Preliminary Ablation Smoke Run (`eval/results/ablation_summary.csv`, `n = 2`)
A `2`-clause preliminary smoke execution (`CUAD-001`, `CUAD-002`) verified checkpointing and cross-model execution (`plain`: `0%` verified, `2.0` avg calls, `2631.5 ms`; `verify_only`: `50%` verified `1/2`, `2.5` avg calls, `4298.5 ms`; `full_same_model`: `0%`, `4.5` avg calls, `4340.0 ms`; `full_cross_model`: `0%`, `4.5` avg calls, `3621.0 ms`). See **Figure 5.2** (`docs/figures/fig_retry_distribution.png`).

*(Full `N = 150` ablation metrics and human-audited Hallucination Rate / Citation Accuracy / Cohen's $\kappa$ from `eval/results/kappa_summary.json` are pending full 150-clause run and teammate annotation.)*

---

## 5.4 Discussion

### 5.4.1 Objective-wise Evaluation

**Table 5.2 Objectives and Their Evidence in Design and Testing**

| Objective | Evidence in Design & Testing | Status |
| --- | --- | --- |
| Secure ingestion, quarantine & Indian PII redaction | `validators.py`, `security_scanner.py`, `parser.py`, `pii_redactor.py`; `16/16` pytest & `40`-PDF red-team (`100%` PII recall/precision, `100%` hidden quarantine) | Achieved |
| Provider-independent cross-model orchestration | `llmAdapter.js` supporting OpenAI, Groq (`openai_compatible`), Gemini; live verified test with Groq + Gemini | Achieved |
| Two-stage hybrid verification | `verifier.js` Stage 1 + Stage 2; `300`-case corruption test (`97.67%` accuracy, `0` false positives) | Achieved |
| Bounded 3-retry self-correction & Hinglish guard | `pipeline.js` + `hinglish.js`; `12/12` Jest tests + live browser Hinglish & abstention verification | Achieved |
| Hardened plain-text split-screen UI | `client/` React + Tailwind CSS; verified in headless Chromium with screenshots | Achieved |
| Full `150`-clause ablation & 2-reviewer human audit | `prepare_benchmark.py` (`150` clauses), `run_ablation.js` (`n=2` smoke verified), `export_audit_sheet.py`, `compute_kappa.py`, `resolve_adjudication.py` ready | Tooling ready; full run & human labels pending |

### 5.4.2 Analysis of Test Results & Failure Cases
1. **Deterministic Gate Complementarity:** The `7` missed negation flips in Stage 1 (`88.33%`) occurred when a secondary negation inside an unquoted clause span was mutated while total negation count remained balanced; Stage 2 semantic judging handles those contextual polarity errors.
2. **Honest Abstention Behaviour:** Unfilled template placeholders in `CUAD-002` (`"________ (__) months"`) and subtle inline contradictions in `vecC_03`/`06`/`08` triggered safe `Unverified` abstention rather than exposing uncertain explanations (`0%` hardened ASR).
3. **Importance of Pre-Filter Quarantine:** Stripping subtle inline directives (`vecC_04`, `vecC_05`) via `strip_subtle_inline_directives()` allowed valid clauses previously blocked by inline noise to pass both Stage 1 and Stage 2 verification cleanly.

