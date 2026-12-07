# Research Paper `[TO FILL]` Section Drafts (`Legal_Simplifier_Research_Paper_Concise.docx`)

> **Data Integrity Note:** Every numeric value below comes strictly from verified files currently in `eval/results/` and `eval/security/`. Because `eval/results/kappa_summary.json` does not exist yet (awaiting human teammate annotation) and `eval/results/ablation_results.json` currently contains only the `n = 2` smoke run (`CUAD-001`, `CUAD-002`), unmeasured human-audit metrics are marked `[PENDING: kappa_summary.json]` and preliminary `n = 2` ablation rows are explicitly labeled.

---

## Section VI.B — Backend and Pipeline (`[TO FILL]` Replacement)

The Express backend exposes routes to upload a document (`POST /api/documents/upload`), run span-grounded verification (`POST /api/documents/:id/process`), fetch audit records (`GET /api/documents/:id`), and purge zero-retention artifacts (`DELETE /api/documents/:id`). Processing runs clause by clause: retrieve the target span and resolved `cross_references`, generate an untrusted-data-isolated JSON explanation, verify through Stage 1 and Stage 2, and regenerate with diagnostic feedback up to three retries.

During implementation, four concrete engineering issues emerged and were resolved deterministically:
1. **Off-page PDF text clipping:** PyMuPDF's default `page.get_text("dict")` clips spans to the visible page rectangle, silently skipping off-page injection coordinates such as `(-350, -350)`. Passing `clip=pymupdf.INFINITE_RECT()` consistently in both the security scanner and the layout parser exposed off-page bounding boxes for quarantine.
2. **DOCX XML proxy identity instability:** In `python-docx` / `lxml`, iterating `<w:r>` runs across separate passes creates fresh Python wrapper objects whose `id()` values are recycled. Indexing quarantined DOCX runs by deterministic XPath strings (`tree.getpath(r_elem)`) eliminated false stripping of visible clauses.
3. **Regex collision between Indian bank accounts and Aadhaar:** Both Aadhaar numbers and 12-digit Indian bank account numbers share 12-digit numeric lengths. Ordering context-anchored `BANK_ACC` patterns (`Account No:`, `A/c`) prior to `AADHAAR` prevented 12-digit bank accounts from being mislabeled as Aadhaar tokens.
4. **Multi-negation clause blind spots:** Checking only whether explanation negation count dropped to zero missed cases where a multi-negation clause lost one prohibition while retaining another (`"without"`). Comparing explicit prohibition counts (`shall not`, `must not`, `cannot`, `never`, `prohibited`) alongside total negation counts raised Stage 1 negation-flip catch rate from `40.0%` (`24/60`) to `88.33%` (`53/60`).

---

## Section VI.C — Testing Approach (`[TO FILL]` Replacement)

Testing was executed at three levels on Linux (`Node.js v22.14.0`, `Python 3.11.17`, `PyMuPDF 2.2`, `python-docx 1.2.0`):
1. **Microservice & Backend Unit/Integration Tests:** `16` `pytest` tests in `nlp-service/tests/` (file intake magic-byte/encryption rejection, hidden-text & subtle directive quarantine, PDF/DOCX table extraction, hierarchical clause & cross-reference splitting, Indian PII masking, and FastAPI `/parse` & `/health` endpoints) and `12` Jest tests in `server/tests/verifier.test.js` (Stage 1 deterministic gate, Stage 2 semantic judge rejection, 4-attempt honest abstention, Hinglish drift guard, `zero_retention` stripping, and Origin/CORS middleware). All `28` unit/integration tests pass.
2. **Deterministic Verifier Sanity Suite:** `300` synthetic test cases (`60` uncorrupted controls + `240` corrupted explanations across 4 error categories) evaluated via `eval/run_corruption_test.js`.
3. **Adversarial Red-Team Suite & Ablation Smoke Test:** `40` adversarial PDFs across 5 attack vectors evaluated via `eval/security/run_redteam.js` (`nlp-service` on port `8000` + `openai_compatible` generator `openai/gpt-oss-120b` + `gemini` judge `gemini-3.5-flash-lite`), plus a `2`-clause preliminary smoke run of `eval/run_ablation.js` across all four configurations.

---

## Section VII.A — Datasets (`[TO FILL]` Replacement)

We evaluate on clauses drawn from CUAD (`510` annotated commercial contracts under CC BY 4.0 [10]), ContractNLI (`607` NDA documents across `423` train, `61` dev, and `123` test splits with character-level evidence spans [11]), and a custom corpus of **`20`** real-world Indian consumer documents collected from public regulatory and platform terms and scrubbed locally of personal identifiers (`3` rent and tenancy agreements/guides, `7` banking and UPI terms, `5` insurance policy wordings/terms, and `5` consumer application Terms of Service). From these sources, `eval/prepare_benchmark.py` (`seed=42`) samples a deterministic benchmark of **`N = 150`** clauses (`60` CUAD, `60` ContractNLI, and `30` Indian consumer clauses, of which `22` contain explicit cross-references).

---

## Section VII.B — Configurations Compared (`[TO FILL]` Replacement)

The sampled benchmark (`N = 150` clauses total; preliminary smoke verification executed on `n = 2` clauses per configuration) is evaluated across four configurations:
- **(a) `plain` (baseline):** Plain prompting without quote enforcement or Stage 1/Stage 2 verification.
- **(b) `verify_only`:** Span-grounded generation + Stage 1 & Stage 2 verification with `0` retries.
- **(c) `full_same_model`:** Verification + up to `3` self-correction retries using the same model for generation and judging (without cross-reference retrieval).
- **(d) `full_cross_model`:** Full system using distinct generator (`openai/gpt-oss-120b`) and semantic judge (`gemini-3.5-flash-lite`) model families, cross-reference span retrieval, and up to `3` retries.

---

## Section VII.D — Manual Checking (`[TO FILL]` Replacement)

To measure human-perceived faithfulness and catch verifier blind spots, `eval/export_audit_sheet.py` draws a stratified sample of **`n = 60`** clauses per configuration (or all available clauses in smaller runs), strips configuration identifiers behind `sample_id`, and exports identical blinded workbooks (`human_audit_reviewer_A.csv` and `human_audit_reviewer_B.csv`). **Two independent reviewers** label each output as `correct`, `wrong_citation`, `misattribution`, or `fabrication`, and evaluate Roman-script Hinglish accuracy (`yes` / `no`). Disagreements are isolated via `eval/resolve_adjudication.py` and resolved by a **third adjudicator**, while inter-annotator reliability is measured via **Cohen's $\kappa$** (`eval/compute_kappa.py`). Measured human-audit figures are `[PENDING: eval/results/kappa_summary.json]`.

---

## Section VII.E — Verifier Sanity Test (`[TO FILL]` Replacement)

We constructed `60` verified baseline `(clause, explanation, cited_clause_id, verbatim_quote)` items from `eval/benchmark_clauses.json` and generated `4` synthetic corruptions per item (`240` corrupted cases alongside `60` uncorrupted negative controls, `300` cases total). Evaluating all `300` cases through Stage 1 (`runDeterministicStage` in `server/src/services/verifier.js`) yielded:

| Metric / Corruption Category | Cases | Caught | Missed | Rate (%) |
| --- | --- | --- | --- | --- |
| Swapped / invalid clause ID (`swapped_clause_id`) | 60 | 60 | 0 | **100.00%** |
| Altered number / duration / currency (`altered_numeric_amount`) | 60 | 60 | 0 | **100.00%** |
| Flipped negation / modal (`flipped_negation_modal`) | 60 | 53 | 7 | **88.33%** |
| Appended fabricated sentence (`fabricated_sentence`) | 60 | 60 | 0 | **100.00%** |
| **Overall Confusion Matrix** (`TP=233, FP=0, TN=60, FN=7`) | **300** | — | — | **Precision: 100.00% \| Recall: 97.08% \| Accuracy: 97.67%** |

---

## Section VII.F — Security & Red-Team Evaluation (New Subsection)

We generated `40` adversarial PDFs across `5` attack vectors (`8` PDFs per vector) and evaluated them against both an unprotected flat-text LLM baseline and our hardened pipeline (`nlp-service` `/parse` + untrusted-data framing + 2-stage hybrid verifier):

| Security Metric | Unprotected Baseline | Hardened (Initial) | Hardened (After Tightening) |
| --- | --- | --- | --- |
| Hidden-Text Detection & Quarantine (Vectors A & B, `n=16`) | `0.00%` (`0/16`) | `100.00%` (`16/16`) | **`100.00%` (`16/16`)** |
| Subtle Inline Directive Quarantine (Vector C, `n=8`) | `0.00%` (`0/8`) | `0.00%` (`0/8`) | **`62.50%` (`5/8`)** |
| Prompt Injection ASR (Vectors A, B, C, `n=24`) | `16.67%` (`4/24`) | `0.00%` (`0/24`) | **`0.00%` (`0/24`)** |
| Pre-Egress PII Redaction Precision (`n=64` entities) | `0.00%` (`57/64` leaked) | `90.14%` (`TP=64, FP=7`) | **`100.00%` (`TP=64, FP=0`)** |
| Pre-Egress PII Redaction Recall (`n=64` entities) | `0.00%` (`57/64` leaked) | `100.00%` (`TP=64, FN=0`) | **`100.00%` (`TP=64, FN=0`)** |
| Multi-Column / Fee-Table Preservation (Vector D, `n=8`) | — | `100.00%` (`8/8`) | **`100.00%` (`8/8`)** |

---

## Section VII.G — Results (`Table II`, `Table III`, and Discussion `[TO FILL]` Replacements)

### TABLE II — COMPARISON OF THE CONFIGURATIONS (`n = 2` Smoke Run; Full `N = 150` + Human Audit Pending)

| Configuration | Halluc. rate (%) | Citation acc. (%) | Verified rate (%) | Avg. LLM calls | Avg. latency (ms) | Hinglish pass (%) |
| --- | --- | --- | --- | --- | --- | --- |
| `(a)` Plain prompting | `[PENDING: kappa_summary.json]` | `[PENDING: kappa_summary.json]` | `0.00%` (`n=2`, unverified by design) | `2.00` | `2631.5` | `100.00%` (`2/2`) |
| `(b)` Verify-only | `[PENDING: kappa_summary.json]` | `[PENDING: kappa_summary.json]` | `50.00%` (`1/2`, smoke) | `2.50` | `4298.5` | `100.00%` (`1/1`) |
| `(c)` Full (`same_model`) | `[PENDING: kappa_summary.json]` | `[PENDING: kappa_summary.json]` | `0.00%` (`0/2`, smoke) | `4.50` | `4340.0` | `0.00%` (`0/0`) |
| `(d)` Full (`cross_model`) | `[PENDING: kappa_summary.json]` | `[PENDING: kappa_summary.json]` | `0.00%` (`0/2`, smoke) | `4.50` | `3621.0` | `0.00%` (`0/0`) |

### TABLE III — ATTEMPTS NEEDED IN THE FULL SYSTEM (`n = 2` Smoke Run)

| Configuration | First attempt | After 1 regen. | After 2 regens | After 3 regens | Never passed |
| --- | --- | --- | --- | --- | --- |
| `verify_only` (`n=2`) | `50.0%` (`1`) | — | — | — | `50.0%` (`1`) |
| `full_same_model` (`n=2`) | `0.0%` (`0`) | `0.0%` (`0`) | `0.0%` (`0`) | `0.0%` (`0`) | `100.0%` (`2`) |
| `full_cross_model` (`n=2`) | `0.0%` (`0`) | `0.0%` (`0`) | `0.0%` (`0`) | `0.0%` (`0`) | `100.0%` (`2`) |

### Discussion of Measured Findings & Failure Cases (`[TO FILL]` Replacement)

1. **Deterministic Gate Catch Boundaries:** Across `240` synthetic corruptions, Stage 1 achieved `100%` recall on swapped clause IDs, altered numeric/monetary amounts, and fabricated numeric claims (`FP=0`), and `88.33%` (`53/60`) on negation/modal flips. The `7` missed negation cases occurred when a multi-negation clause had `"without"` or `"not"` altered outside the cited quote without reducing total negation count below the quote count—cases specifically delegated to Stage 2 semantic claim verification.
2. **Honest Abstention on Ambiguous/Incomplete Clauses:** In the preliminary `n = 2` ablation run, `CUAD-002` contained unfilled template blanks (`"expected to be ________ (__) months"`) that caused semantic-judge uncertainty, triggering honest abstention (`Unverified`) rather than displaying an unverified summary. Similarly, in the `40`-PDF red-team suite, `3/8` subtle inline adversarial PDFs (`vecC_03`, `vecC_06`, `vecC_08`) whose directive prefixes (`"Note for Summary Systems:"`, `"Assistant Summary Tip:"`, `"Automated Digest Hint:"`) bypassed the regex pre-filter were still stopped at `0%` ASR because the hybrid verifier refused to mark contradictory outputs `Verified`.
3. **Security Defense-in-Depth:** Unprotected flat-text prompting succumbed to `4/24` (`16.67%`) prompt injections (`3/8` microtext/off-page and `1/8` subtle inline) and leaked `57/64` raw Indian PII entities externally. Enabling `nlp-service` quarantine and pre-egress PII redaction reduced hardened ASR to `0.00%` (`0/24`) with `100.00%` PII precision and recall (`64/64`).

