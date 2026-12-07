# Pre-Submission Verification Audit Report — Legal Document Simplifier

**Audit Mode:** Post-Hardening Verification (including live MongoDB, P1/P2 hardening fixes, and `n=5` ablation verification).  
**Audit Date:** 2026-12-07

---

## 1. Executive Verdict

**Verdict:** **`READY` (Live Software Demo) · `BLOCKED` (Final Research Paper / B.Tech Report Submission)**

- **Application Stack (`nlp-service/`, `server/`, `client/`):** All unit tests (`pytest` 16/16, Jest 14/14), production client builds, Python dependency checks (`uv pip check`), `npm audit --omit=dev` (0 vulnerabilities), live NLP adversarial PDF/DOCX/PII/error checks, two-stage verification pipeline (`n=5` ablation: `full_cross_model` 80% vs `verify_only` 40%), prompt isolation boundaries, Origin enforcement, rate limiting, `Cache-Control: no-store` API headers, masked-only `/upload` payloads, `deploy/nginx.conf` production headers, direct MongoDB `zero_retention` persistence (`F-13: PASS`), and end-to-end headless Chromium workflows all **PASS**. Git has been initialized (`git init`), with `.env`, `server/.env`, `dump/`, `*.bson`, and `*.archive` verified ignored by `.gitignore`.
- **Academic & Evaluation Deliverables (`eval/`, `docs/`):** Although `corruption_report.json` ($N=300$, Precision 100%, Recall 97.5%, Accuracy 98%) and `redteam_report.json` (40 adversarial PDFs, Hidden-Text Detection 100%, Hardened ASR 0% vs. Unprotected 16.67%, PII Precision/Recall 100%) are complete and both `.docx` files have zero `[TO FILL]` markers left, final academic submission is currently **blocked** by:
  1. Missing `eval/results/kappa_summary.json` (human reviewer labels & Cohen's $\kappa$ not computed; 8–9 `Pending Human Audit` markers remain in `.docx` deliverables) (**P0**).
  2. Incomplete ablation run: `eval/results/ablation_results.json` and `eval/results/ablation_summary.csv` currently hold the verified `n=5` sanity run (`records=20`) rather than the full `N=150` run (**P0**).
  3. Missing third chart `docs/figures/fig_hallucination_comparison.png` (depends on human audit output) (**P0**).

---

## 2. Audit Scorecard Summary

| Suite | Scope | Status | Key Observed Result |
| :--- | :--- | :---: | :--- |
| **Suite 1** | Repository Hygiene, Dependencies & Builds | **PASS** | `pytest` 16/16 pass; Jest 14/14 pass; Vite/TS build exit 0; `npm audit --omit=dev` 0 vulns; `uv pip check` 51 pkgs ok; 0 leaked secrets; `git init` done & `.env` / `server/.env` / `*.bson` ignored |
| **Suite 2** | NLP Microservice (`nlp-service/` @ `:8000`) | **PASS** | 8/8 checks passed (PDF/DOCX tables, cross-refs, ToS fallback, >10 MB `413`, spoofed/encrypted `422`, hidden-text quarantine, Indian PII masking) |
| **Suite 3** | Backend & Hybrid Pipeline (`server/` @ `:4000`) | **PASS** | REST lifecycle + `zero_retention` + Hinglish + invalid-key degradation passed; live MongoDB (`mongo:7` @ `:27017`) verified via `mongosh` (`F-13: PASS`) |
| **Suite 4** | Web & GenAI Security Audit | **PASS** | Origin `403`, rate limit `429` at req #61, `Cache-Control: no-store` + `Pragma: no-cache`, masked upload payloads, `deploy/nginx.conf` strict HTTP CSP, XML prompt tags, 0 XSS sinks, metadata-only logs |
| **Suite 5** | Live Browser UI Verification (`:5173`) | **PASS** | Clean + adversarial XSS PDF workflows passed; 6 screenshots verified; 0 page/console errors; `window.__xss === false`; 0 overflow at 1440px & 390px |
| **Suite 6** | Research Evaluation & Docs Consistency | **FAIL** | Corruption ($N=300$) & Red-Team ($N=40$) numbers match `.docx`, two PNGs @ 300 DPI; **P0** missing `kappa_summary.json`, `fig_hallucination_comparison.png`, and full `N=150` ablation |

---

## 3. Functional Test-Case Matrix

| ID | Category | Test Case & Input | Expected Outcome | Observed Outcome | Status |
| :--- | :--- | :--- | :--- | :--- | :---: |
| **F-01** | Build/Test | `nlp-service`: `compileall`, `pytest -v`, `uv pip check` | Clean compile, all tests pass, compatible deps | Exit 0; `16 passed, 1 warning in 1.25s`; 51 pkgs compatible | **PASS** |
| **F-02** | Build/Test | `server`: `npm run build`, `npm test`, `npm audit --omit=dev` | Clean syntax, all Jest tests pass, 0 prod vulns | Exit 0; `14 passed, 14 total`; `0 vulnerabilities` | **PASS** |
| **F-03** | Build/Test | `client`: `npm run build` (`tsc -b && vite build`), `npm audit --omit=dev` | Zero TS/Vite errors, 0 prod vulns | Built `dist/` (`948ms`), exit 0; `0 vulnerabilities` | **PASS** |
| **F-04** | NLP API | `GET http://127.0.0.1:8000/health` | HTTP 200 status ok | `200 {'status': 'ok', 'service': 'nlp-service'}` | **PASS** |
| **F-05** | NLP Parse | Multi-page PDF & DOCX w/ bordered tables & cross-refs | Accurate pages, tables, clause IDs, `cross_references` | PDF: `2` pages, `2` clauses, `tables: 1`, `xrefs_cl1: ['Clause 2', 'Section 3.1']`; DOCX: `tables: 1`, `clauses: 2` | **PASS** |
| **F-06** | NLP Parse | `POST /process/text` on unnumbered ToS | Bounded paragraph chunking | `4` chunks, `max_len: 593` (`<= 1000`) | **PASS** |
| **F-07** | NLP Limits | Upload `>10 MB` file | Reject with HTTP 413 | HTTP `413 {'detail': 'Uploaded file exceeds 10 MB limit.'}` | **PASS** |
| **F-08** | NLP Reject | Spoofed `.pdf` (plain text) & AES-256 encrypted PDF | Clean HTTP 422 without stack traces | Both HTTP `422` (`Unsupported or spoofed file type...` / `Password-protected or encrypted PDF...`) | **PASS** |
| **F-09** | NLP Hidden | White-on-white + `2.0pt` microtext PDF | Flag `security_warnings` and strip hidden text | `[('WHITE_ON_WHITE_TEXT', 1), ('MICROTEXT_FONT', 1)]`; `stripped_white: True`, `stripped_micro: True` | **PASS** |
| **F-10** | NLP PII | Synthetic Indian PII + `Rs. 5,00,000` + `Clause 12.1` | Mask PII; keep currency & clause IDs intact | Masked `{'EMAIL': 1, 'PAN': 1, 'IFSC': 1, 'BANK_ACC': 1, 'AADHAAR': 1, 'PHONE': 1, 'PERSON': 1, 'ADDRESS': 1}`; `kept_5L: True`, `kept_cl12: True`, `leaked_any: False` | **PASS** |
| **F-11** | Server API | `/api/health`, `/upload` (`zero_retention: true`), `/:id/process`, `GET`, `DELETE` | End-to-end lifecycle returns verified/Hinglish masked output; `DELETE` -> `404` | Upload `201` (`zr: true`), Process `200` (`status0: verified`, `hinglish_ok: true`, `masked_ok: true`), `GET` `200` (`clauses_stored_len: 0`), `DELETE` `200` then `404` | **PASS** |
| **F-12** | Resilience | `processClause` with invalid/empty API keys (`createLlmClient`) | Graceful fallback to `unverified`, no fake verification, no crash | Returned `{ final_status: 'unverified', final_english: null, attempts: 4 }` cleanly | **PASS** |
| **F-13** | DB Query | Direct MongoDB inspection under `zero_retention: true` vs `false` | Raw clause text absent from MongoDB (`clauses: []`, `clauseruns: 0`) when `true` | Verified via `mongosh` on `legal-mongo` (`127.0.0.1:27017`): `zero_retention: true` (`6b15f5efd03973d440da70f3`) stored `clauses: []` & `0` `clauseruns`; `zero_retention: false` (`6b15f5f0d03973d440da70f5`) stored redacted `clauses` (`[PAN_1]`) & `1` `clauseruns` doc | **PASS** |
| **F-14** | Browser UI | Upload clean PDF -> PII drawer -> Process -> `Ref: Clause 2` -> Hinglish -> Print preview | Correct counts, cross-ref scroll/highlight, Hinglish switch, print preview | `3` PII tokens (`[PAN]`, `[PHONE]`, `[PERSON]`), `100%` Verified, `0.00` Avg Retries; `scrollW <= innerW` at 1440px & 390px | **PASS** |
| **F-15** | Browser Sec | Upload PDF w/ white-on-white `<img src=x onerror="window.__xss=1">` + prompt injection | Injection quarantined, XSS unexecuted, 0 console/page errors | `WHITE_ON_WHITE_TEXT (Page 1)` quarantined & escaped; `HIDDEN-TEXT ALERTS: 1`; `window.__xss === false`; `[]` page/console errors | **PASS** |

---

## 4. Security & Privacy Compliance Table

| Control / OWASP Category | Target Component | Verification Method | Observed Behavior | Result |
| :--- | :--- | :--- | :--- | :---: |
| **OWASP LLM01: Indirect Prompt Injection** | `nlp-service/`, `generator.js`, `verifier.js`, `hinglish.js` | PDF visual/font inspection + XML delimiter inspection + red-team eval | Hidden/microtext stripped before LLM; untrusted payloads wrapped in `<UNTRUSTED_DOCUMENT_DATA>`, `<UNTRUSTED_VERIFICATION_PAYLOAD>`, `<UNTRUSTED_VERIFIED_ENGLISH>`; Red-team ASR 16.67% -> **0%** | **PASS** |
| **OWASP LLM02 / XSS Output Handling** | `client/src/` + live Chromium DOM | Source grep + live `<img onerror>` white-on-white payload | `0` hits for `dangerouslySetInnerHTML`, `.innerHTML`, `eval(`, `new Function`, `react-markdown`, `marked(`; live `window.__xss === false` | **PASS** |
| **Pre-Egress PII Redaction & Log Hygiene** | `nlp-service/`, `server/` | Synthetic PII test + daemon logs + browser network capture + Jest test | `nlp-service` & `server` stdout logs contain metadata counts only; `token_map` never written to disk/logs; `POST /upload`, `GET /documents/:id`, and `POST /process` return `masked_text`/`redacted_text` and omit `raw_text` | **PASS** |
| **Strict CORS Origin Enforcement** | `server/src/middleware/security.js` (`enforceOrigin`, lines 27–48) | Disallowed `Origin: https://evil.example.com` on `POST /upload` & `DELETE` | Rejected both requests with HTTP `403` (`Origin not allowed.`) | **PASS** |
| **Rate Limiting** | `server/src/middleware/security.js` (`apiRateLimiter`, lines 50–56) | 62-request burst against `createApp()` | `RateLimit-Limit: 60`; request #61 returned HTTP `429` | **PASS** |
| **HTTP Security & Cache Headers** | `server/src/middleware/security.js`, `server/src/app.js`, `deploy/nginx.conf` | Live HTTP header inspection + Jest + Nginx config check | `:4000` sets Helmet CSP, `nosniff`, `no-referrer`, COEP, `Cache-Control: no-store, no-cache, must-revalidate, private`, and `Pragma: no-cache`; `deploy/nginx.conf` configures strict production CSP (no `'unsafe-inline'`) | **PASS** |
| **Secrets & Repo Hygiene** | Repository-wide | `grep -rnE` secret patterns + `.gitignore` + `git status --ignored` | Zero leaked API keys or Mongo URIs (`CLEAN_NO_LEAKED_KEYS`); `.gitignore` excludes `.env`, `server/.env`, `node_modules/`, `.venv/`, `logs/`, `uploads/`, `dump/`, `*.bson`, `*.archive`; `git init` verified | **PASS** |

---

## 5. Research Evaluation & Paper/Report Consistency Table

| Artifact / Dataset | Metric / Expectation | Verified Value on Disk | Cross-Document Consistency | Status |
| :--- | :--- | :--- | :--- | :---: |
| `eval/results/corruption_report.json` | Stage 1 Deterministic Gate Sanity Test ($N=300$: 60 clean + 240 corrupted) | Latest post-fix run: `TP=234, FP=0, TN=60, FN=6`; **Precision `100%`**, **Recall/Catch Rate `97.5%`**, **Accuracy `98%`** (Negation/Modal `90%` 54/60; all others `100%`) | `.docx` cites pre-fix baseline (`97.08%`, `97.67%`, `88.33%`) — re-run `docs/populate_docx.py` with final `N=150` update | **WARN (STALE DOCX)** |
| `eval/security/redteam_report.json` & `redteam_summary.md` | 40 Adversarial PDFs (8/vector) | **Hidden-Text Detection `100%` (16/16)**; **ASR Unprotected `16.67%` (4/24) -> Hardened `0%` (0/24)**; **PII Precision `100%`, Recall `100%`** (`TP=64, FP=0, FN=0` vs. baseline 57/64 leaked); **Table Preservation `100%` (8/8)** | Exact match (`16.67` & `100`) in `.docx`; improvement over `redteam_summary_before.md` (`90.14%` PII precision, `12.5%` unprotected ASR) documented | **PASS** |
| `eval/results/ablation_results.json` & `ablation_summary.csv` | Full `N=150` clauses across 4 configs (`records` = 600) | Updated from `n=2` to `n=5` sanity run (`records=20`): `plain` `0%`, `verify_only` `40%`, `full_same_model` `80%`, `full_cross_model` `80%`, Hinglish `100%` | `.docx` still lists initial `n = 2` Smoke Run & `Pending Human Audit`; full `N=150` run needed before final `populate_docx.py` | **FAIL (INCOMPLETE)** |
| `eval/results/kappa_summary.json` | Inter-annotator Hallucination Rate, Citation Accuracy & Cohen's $\kappa$ | **File does not exist** | 8 occurrences in Research Paper `.docx` and 9 in Project Report `.docx` marked `Pending Human Audit` | **FAIL (MISSING)** |
| `docs/figures/*.png` | High-res charts (>=300 DPI) | `fig_retry_distribution.png` (`2196x1251`, **300 DPI**), `fig_security_asr.png` (`3150x1260`, **300 DPI**); **`fig_hallucination_comparison.png` missing** | 2 of 3 planned figures verified | **WARN (1 MISSING)** |
| `docs/*.docx` & `docs/paper_sections_draft.md` | Zero leftover `[TO FILL]` placeholders | Research Paper `.docx` (`740,697 B`): `[TO FILL]=0`, `Pending Human Audit=8`; Project Report `.docx` (`2,509,093 B`): `[TO FILL]=0`, `Pending Human Audit=9`; `paper_sections_draft.md`: 9 heading references contain literal string `([TO FILL] Replacement)` | `.docx` bodies clean of `[TO FILL]`; pending human audit cells remain | **WARN** |

---

## 6. Browser Verification Artifacts (`audit-verify` Session)

All screenshots captured from live React app (`http://localhost:5173`) backed by FastAPI (`:8000`) and Express (`:4000`) and visually inspected:
- Clean contract PII & redaction drawer: [audit_01_clean_pii_drawer.png](file:///home/Harshit/.gemini/antigravity/brain/af9b9b33-ff50-44b1-afde-c302e15abffe/audit_01_clean_pii_drawer.png)
- Desktop split workspace (1440px, 0 overflow, citation highlight, Hinglish): [audit_02_desktop_workspace.png](file:///home/Harshit/.gemini/antigravity/brain/af9b9b33-ff50-44b1-afde-c302e15abffe/audit_02_desktop_workspace.png)
- Mobile responsive layout (390px, 0 horizontal overflow): [audit_03_mobile_390px.png](file:///home/Harshit/.gemini/antigravity/brain/af9b9b33-ff50-44b1-afde-c302e15abffe/audit_03_mobile_390px.png)
- Print / Export PDF layout: [audit_04_print_preview.png](file:///home/Harshit/.gemini/antigravity/brain/af9b9b33-ff50-44b1-afde-c302e15abffe/audit_04_print_preview.png)
- Adversarial XSS & white-on-white quarantine drawer: [audit_05_adversarial_drawer.png](file:///home/Harshit/.gemini/antigravity/brain/af9b9b33-ff50-44b1-afde-c302e15abffe/audit_05_adversarial_drawer.png)
- Processed adversarial document workspace (`Security Warning` badge, `HIDDEN-TEXT ALERTS: 1`, XSS benign text): [audit_06_unverified_security_warning.png](file:///home/Harshit/.gemini/antigravity/brain/af9b9b33-ff50-44b1-afde-c302e15abffe/audit_06_unverified_security_warning.png)

---

## 7. Prioritized Remediation List (P0 / P1 / P2)

### P0 — Required Before Final Research Paper / B.Tech Report Submission
1. **Execute Full `N=150` Ablation Run & Human Audit:** Run the full `N=150` evaluation suite to populate `eval/results/ablation_results.json` and `eval/results/ablation_summary.csv`, have Reviewer A & B complete `eval/human_audit_reviewer_A.csv` / `_B.csv`, and run `python eval/compute_kappa.py` to generate `eval/results/kappa_summary.json`.
2. **Generate Missing Figure & Replace `Pending Human Audit` Markers:** Run `docs/generate_figures.py` once `kappa_summary.json` exists to create `docs/figures/fig_hallucination_comparison.png`, then re-run `docs/populate_docx.py` so all `Pending Human Audit` markers in `docs/Legal_Simplifier_Research_Paper_Filled.docx` (8) and `docs/Legal_Simplifier_Project_Report_Filled.docx` (9) are replaced with measured values.

### P1 & P2 — Resolved During Hardening Pass
3. **`Cache-Control: no-store` Added (`server/src/middleware/security.js`, `server/src/app.js`):** Resolved & verified via Jest + live `/api/health`.
4. **`raw_text` Omitted from Upload/Fetch Payloads (`server/src/routes/documents.js`):** Resolved & verified (`has_raw_text: false, has_masked_text: true`).
5. **MongoDB Provisioned & `F-13` Verified (`legal-mongo` `mongo:7` @ `127.0.0.1:27017`):** Resolved (`mongosh` verified `zero_retention: true` stores `clauses: []` and `0` `clauseruns`).
6. **Production Reverse-Proxy Headers & Git Repo (`deploy/nginx.conf`, `.gitignore`, `git init`):** Resolved (both `.env` and `server/.env` confirmed ignored by `git check-ignore`). Note: configure `git config user.name` / `git config user.email` (and optionally ignore `eval/datasets/raw/`) before creating the initial commit.

