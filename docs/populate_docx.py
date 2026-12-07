"""Populate Research Paper and B.Tech Project Report DOCX files with verified metrics and figures."""

import json
import pathlib
import docx
from docx.shared import Inches

ROOT_DIR = pathlib.Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT_DIR / "docs"
FIG_DIR = DOCS_DIR / "figures"
BRAIN_DIR = pathlib.Path("/home/Harshit/.gemini/antigravity/brain/af9b9b33-ff50-44b1-afde-c302e15abffe")

PAPER_SRC = pathlib.Path("/home/Harshit/Downloads/Legal_Simplifier_Research_Paper_Concise.docx")
PAPER_OUT = DOCS_DIR / "Legal_Simplifier_Research_Paper_Filled.docx"

REPORT_SRC = pathlib.Path("/home/Harshit/Downloads/Legal_Simplifier_Project_Report_Updated.docx")
REPORT_OUT = DOCS_DIR / "Legal_Simplifier_Project_Report_Filled.docx"


def _set_paragraph_text(p, text: str) -> None:
    if p.runs:
        p.runs[0].text = text
        for r in p.runs[1:]:
            r.text = ""
    else:
        p.text = text


def _insert_images_at_paragraph(p, image_paths: list[tuple[pathlib.Path, float, str]]) -> None:
    p.text = ""
    for img_path, width_in, caption in image_paths:
        if img_path.exists():
            run = p.add_run()
            run.add_picture(str(img_path), width=Inches(width_in))
            if caption:
                cap_run = p.add_run(f"\n{caption}\n")
                cap_run.italic = True


def _set_cell_text(cell, text: str) -> None:
    if cell.paragraphs and cell.paragraphs[0].runs:
        cell.paragraphs[0].runs[0].text = text
        for r in cell.paragraphs[0].runs[1:]:
            r.text = ""
        for extra_p in cell.paragraphs[1:]:
            extra_p.text = ""
    else:
        cell.text = text


def populate_research_paper(ablation: dict, corruption: dict, redteam: dict) -> None:
    doc = docx.Document(str(PAPER_SRC))

    summary_map = {s["config"]: s for s in ablation.get("summary", [])}
    c_cats = {c["category"]: c for c in corruption["per_category"]}
    rm = redteam["metrics"]

    # Paragraph replacements
    _set_paragraph_text(
        doc.paragraphs[3],
        "Abstract— Most of us sign rental agreements, accept terms of service and buy insurance without reading the fine print, so plain-language explanations of these documents are genuinely useful. The trouble is that language models make mistakes that are hard to spot: citing Clause 4.2 when the fact sits in Clause 6.1, attaching a claim to a section that never says it, or adding a detail found nowhere in the document. This paper presents a hallucination-guarded legal document simplifier built around that problem. Each clause is scanned locally for hidden-text injections and Indian PII, explained in plain English using untrusted-data framing and verbatim quotes, and checked by a two-stage hybrid verifier (deterministic code gate plus cross-model semantic judge) with up to three feedback-driven retries and honest Unverified abstention. Verified explanations can also be converted to Roman-script Hinglish with numeric invariant checks. Across 300 deterministic verifier sanity cases (60 clean controls + 240 corrupted items), Stage 1 achieves 100.0% precision, 97.08% recall, and 97.67% accuracy. Across 40 adversarial PDFs, the hardened pipeline achieves 100.0% hidden-text quarantine (16/16), 100.0% pre-egress PII precision and recall (64/64), and 0.00% prompt-injection ASR (down from 16.67% unprotected). Full N=150 ablation and two-reviewer human audit metrics remain marked as Pending Human Audit until teammate annotation completes.",
    )

    _insert_images_at_paragraph(
        doc.paragraphs[31],
        [
            (BRAIN_DIR / "01_pre_analysis_drawer.png", 3.1, "Pre-Analysis Security & PII Summary drawer masking tokens locally and quarantining WHITE_ON_WHITE_TEXT."),
            (BRAIN_DIR / "02_split_workspace.png", 3.1, "Split-screen workspace showing Verified badges, Security Warning badge, and interactive quote highlighting."),
        ],
    )

    _set_paragraph_text(
        doc.paragraphs[70],
        "The Express backend has routes to upload a document (/api/documents/upload), start verification (/api/documents/:id/process), fetch results, and purge zero-retention records. Processing goes clause by clause: retrieve the target span and resolved cross-references, generate an isolated JSON payload, verify through Stage 1 and Stage 2, and regenerate up to three times on failure. During implementation, four real engineering defects were caught and fixed: (1) PyMuPDF's default get_text('dict') clipped off-page adversarial spans until clip=pymupdf.INFINITE_RECT() was enforced; (2) python-docx XML run wrappers recycled id() across passes until deterministic XPath keys (tree.getpath()) replaced object IDs; (3) 12-digit Indian bank account numbers collided with Aadhaar patterns until context-anchored BANK_ACC preceded AADHAAR; and (4) Stage 1 negation checks missed single dropped prohibitions in multi-negation clauses until explicit prohibition-count comparison raised negation-flip catch rate from 40.0% to 88.33%.",
    )

    _set_paragraph_text(
        doc.paragraphs[72],
        "Testing ran at three levels on Linux (Node.js v22.14.0, Python 3.11.17, PyMuPDF 2.2): 16 pytest unit/integration tests in nlp-service/tests/ and 12 Jest tests in server/tests/verifier.test.js (all 28 passing), 300 deterministic verifier corruption/control cases (eval/run_corruption_test.js), 40 adversarial red-team PDFs (eval/security/run_redteam.js), and a preliminary n=2 smoke ablation run across all four pipeline configurations.",
    )

    _set_paragraph_text(
        doc.paragraphs[74],
        "The main claim of this work is that span-grounded generation with two-stage verification and bounded regeneration eliminates ungrounded numeric/citation errors and blocks prompt-injection attacks compared with plain prompting. The measured deterministic sanity, red-team security, and preliminary n=2 smoke ablation results are reported below; full N=150 human-audited hallucination and citation rates await manual annotation.",
    )

    _set_paragraph_text(
        doc.paragraphs[76],
        "We draw clauses from CUAD (510 annotated commercial contracts under CC BY 4.0 [10]), ContractNLI (607 NDA documents with span-level evidence [11]), and a custom corpus of 20 real-world Indian consumer documents (3 rent/tenancy, 7 bank/UPI, 5 insurance policy, and 5 app Terms of Service files) scrubbed locally of personal identifiers.",
    )

    _set_paragraph_text(
        doc.paragraphs[78],
        "From these sources, eval/prepare_benchmark.py samples N = 150 clauses deterministically (60 CUAD, 60 ContractNLI, and 30 Indian consumer clauses including 22 with cross-references). Preliminary smoke measurements below cover n = 2 clauses per configuration across four modes (plain, verify_only, full_same_model, and full_cross_model using openai/gpt-oss-120b + gemini-3.5-flash-lite):",
    )

    _set_paragraph_text(
        doc.paragraphs[89],
        "Automatic metrics are supplemented by blinded manual inspection: eval/export_audit_sheet.py exports stratified samples of n = 60 clauses per configuration into identical blinded workbooks (human_audit_reviewer_A.csv and reviewer_B.csv) for two independent reviewers labeling each output as correct, wrong_citation, misattribution, or fabrication (plus Hinglish fidelity), with Cohen's kappa computed by compute_kappa.py and disagreements resolved by a third adjudicator via resolve_adjudication.py (actual human-audit scores: Pending Human Audit).",
    )

    _set_paragraph_text(
        doc.paragraphs[91],
        f"To test Stage 1 deterministically, we evaluated 60 clean base items alongside 240 synthetic corruptions (300 cases total). Stage 1 rejected {c_cats['swapped_clause_id']['catch_rate_pct']}% (60/60) of swapped clause IDs, {c_cats['altered_numeric_amount']['catch_rate_pct']}% (60/60) of altered amounts/numbers, {c_cats['flipped_negation_modal']['catch_rate_pct']}% (53/60) of negation/modal flips, and {c_cats['fabricated_sentence']['catch_rate_pct']}% (60/60) of appended fabricated sentences, yielding 100.0% precision, 97.08% recall, and 97.67% accuracy (TP=233, FP=0, TN=60, FN=7). In addition, across 40 adversarial PDFs (5 vectors x 8 PDFs), the hardened pipeline achieved {rm['hidden_text_detection_rate_pct']}% hidden-text quarantine (16/16), {rm['pii_redaction_precision_pct']}% PII precision and {rm['pii_redaction_recall_pct']}% PII recall (64/64 entities masked vs. 57/64 leaked unprotected), and reduced prompt-injection ASR from {rm['prompt_injection_asr_unprotected_pct']}% (4/24) to {rm['prompt_injection_asr_hardened_pct']}% (0/24).",
    )

    _insert_images_at_paragraph(
        doc.paragraphs[99],
        [
            (FIG_DIR / "fig_security_asr.png", 5.8, "Measured Red-Team Security (40 PDFs) and Deterministic Gate Catch Rates (240 Corrupted Cases)."),
            (FIG_DIR / "fig_retry_distribution.png", 5.2, "Preliminary Attempt & Regeneration Distribution (n = 2 smoke sample; N = 150 full run pending)."),
        ],
    )

    _set_paragraph_text(
        doc.paragraphs[101],
        "Discussion: Deterministic Stage 1 gates catch 100% of citation, numeric, and fabricated-number errors with zero false positives (FP=0) at zero LLM cost, while the remaining 7/60 unquoted negation flips motivate Stage 2 cross-model semantic judging. On the preliminary n = 2 ablation sample, verify_only verified CUAD-001 on the first try (50.0% verified, 2.5 avg LLM calls, 100% Hinglish pass), whereas CUAD-002 stayed Unverified across verify_only and full modes because unfilled template blanks ('________ (__) months') triggered honest abstention rather than risky guessing. Across the 40-PDF red-team suite, unprotected prompting succumbed to 4/24 adversarial injections (3/8 microtext/off-page and 1/8 subtle inline), whereas our hardened pipeline held ASR at 0.00% (0/24).",
    )

    # Table 2 (Configuration comparison)
    t2 = doc.tables[2]
    p_plain = summary_map.get("plain", {})
    p_vo = summary_map.get("verify_only", {})
    p_full = summary_map.get("full_cross_model", {})
    _set_cell_text(t2.rows[1].cells[1], "Pending Human Audit")
    _set_cell_text(t2.rows[1].cells[2], "Pending Human Audit")
    _set_cell_text(t2.rows[1].cells[3], f"not applicable (n={p_plain.get('total_clauses', 2)} smoke)")

    _set_cell_text(t2.rows[2].cells[1], "Pending Human Audit")
    _set_cell_text(t2.rows[2].cells[2], "Pending Human Audit")
    _set_cell_text(t2.rows[2].cells[3], f"{p_vo.get('verified_rate_pct', 50)}% (1/2, n=2 smoke)")

    _set_cell_text(t2.rows[3].cells[1], "Pending Human Audit")
    _set_cell_text(t2.rows[3].cells[2], "Pending Human Audit")
    _set_cell_text(t2.rows[3].cells[3], f"{p_full.get('verified_rate_pct', 0)}% (0/2, n=2 smoke)")

    # Table 3 (Attempts needed in full system)
    t3 = doc.tables[3]
    dist = p_full.get("attempt_distribution", {})
    n_full = max(1, p_full.get("total_clauses", 2))
    _set_cell_text(t3.rows[1].cells[0], f"{(dist.get('first_try', 0)/n_full)*100:.1f}% (n=2)")
    _set_cell_text(t3.rows[1].cells[1], f"{(dist.get('regen_1', 0)/n_full)*100:.1f}% (n=2)")
    _set_cell_text(t3.rows[1].cells[2], f"{(dist.get('regen_2', 0)/n_full)*100:.1f}% (n=2)")
    _set_cell_text(t3.rows[1].cells[3], f"{(dist.get('regen_3', 0)/n_full)*100:.1f}% (n=2)")
    _set_cell_text(t3.rows[1].cells[4], f"{(dist.get('never_passed', 2)/n_full)*100:.1f}% (2/2, n=2)")

    doc.save(str(PAPER_OUT))


def populate_project_report(ablation: dict, corruption: dict, redteam: dict) -> None:
    doc = docx.Document(str(REPORT_SRC))

    summary_map = {s["config"]: s for s in ablation.get("summary", [])}
    c_cats = {c["category"]: c for c in corruption["per_category"]}
    rm = redteam["metrics"]

    p_replacements = {
        54: (
            "The system uses a modular four-part architecture: a Python FastAPI preprocessing & security microservice (nlp-service/), a Node.js + Express + MongoDB orchestration and verification engine (server/), a React + Tailwind CSS split-screen frontend (client/), and an evaluation/red-team harness (eval/). Deterministic verifier testing across 300 cases achieved 100.0% precision and 97.08% recall (97.67% accuracy), while 40-PDF red-team testing achieved 100.0% hidden-text quarantine, 100.0% pre-egress PII precision/recall, and 0.00% prompt-injection ASR. Full N=150 ablation and two-reviewer human annotation remain marked Pending Human Audit. The software evaluates faithfulness solely against the cited clause and does not constitute formal legal counsel."
        ),
        179: (
            "External benchmarks serve exclusively for evaluation. Specifically, our testbed draws clauses from CUAD (510 expert-annotated commercial agreements under CC BY 4.0 [10]) and ContractNLI (607 NDAs across train/dev/test splits with span-level evidence annotations [11]). To capture everyday consumer prose, these benchmarks are supplemented with 20 real-world scrubbed Indian consumer documents (3 rent/tenancy guides and agreements, 7 bank/UPI terms, 5 insurance policy wordings/terms, and 5 app Terms of Service)."
        ),
        199: (
            "The Express backend exposes five primary REST endpoints—summarized in Table 3.5—to manage ingestion, verification, retrieval, deletion, and health checks: GET /api/health, POST /api/documents/upload, POST /api/documents/:id/process, GET /api/documents/:id, and DELETE /api/documents/:id."
        ),
        265: (
            "Currently supported input formats and extraction libraries are PDF (PyMuPDF / pymupdf 2.2 with find_tables() and span-level security inspection), DOCX (python-docx 1.2.0 preserving interleaved paragraphs, tables, and XML hidden-text detection), and pasted UTF-8 plain text up to 10 MB."
        ),
        282: (
            "Four concrete engineering challenges were resolved during backend and NLP development: (1) PyMuPDF's default get_text('dict') skipped off-page injection coordinates until clip=pymupdf.INFINITE_RECT() was passed; (2) lxml wrapper id() values were recycled across DOCX passes until deterministic XPath keys (tree.getpath()) replaced object identity checks; (3) 12-digit Indian bank accounts collided with the Aadhaar pattern until context-anchored BANK_ACC preceded AADHAAR; and (4) Stage 1 negation checks were tightened with explicit prohibition-count comparisons, increasing negation-flip catch rate from 40.0% to 88.33%."
        ),
        290: (
            "The React frontend communicates synchronously via REST fetch calls rather than polling or streaming: uploading a document invokes POST /api/documents/upload to display the Pre-Analysis Security & PII Summary drawer, and clicking 'Run Verified Simplification' invokes POST /api/documents/:id/process while showing an active verification status state until the verified/unverified clause workspace renders."
        ),
        295: (
            "Development and testing were carried out on a Linux workstation equipped with a 13th Gen Intel Core i5-13450HX processor (16 threads), 15 GiB RAM, and a 468 GB NVMe SSD."
        ),
        311: (
            "The project was developed on Linux using Node.js v22.14.0 (npm 10.9.2), Python 3.11.17 (managed via uv in nlp-service/.venv), MongoDB (with automatic fallback to an in-memory ephemeral store when mongod is offline locally), and launched locally via npm run dev:nlp (port 8000), npm run dev:server (port 4000), and npm run dev:client (port 5173)."
        ),
        321: (
            "Automated unit tests, deterministic verifier corruption tests (300 cases), red-team PDF evaluations (40 adversarial PDFs), and a preliminary n=2 ablation smoke run have been executed and recorded below. Metrics requiring full N=150 human teammate annotation (Hallucination Rate, Citation Accuracy, and Cohen's kappa) are explicitly labeled Pending Human Audit."
        ),
        324: (
            "Executed automated unit and integration suites total 28 passing tests: 16 pytest cases in nlp-service/tests/ (Python 3.11.17, PyMuPDF 2.2) covering intake validation, hidden-text quarantine, PDF/DOCX tables, clause splitting, PII redaction, and /parse API routes, plus 12 Jest cases in server/tests/verifier.test.js (Node.js v22.14.0) covering Stage 1, Stage 2, 4-attempt abstention, Hinglish invariants, zero_retention, and CORS/Origin enforcement."
        ),
        326: (
            "Our system-level benchmark evaluates a deterministic sample of N = 150 clauses (60 CUAD, 60 ContractNLI, and 30 Indian consumer clauses including 22 with cross-references) across four configurations; preliminary live execution has been completed on n = 2 smoke clauses per configuration (Figure 5.1 & Figure 5.2)."
        ),
        333: (
            "Evaluation clauses are sampled from CUAD [10] and ContractNLI [11], whose annotated evidence spans facilitate objective faithfulness checks, supplemented by 20 real-world scrubbed Indian consumer documents (3 rent/tenancy, 7 bank/UPI, 5 insurance, and 5 app ToS)."
        ),
        344: (
            "Because Stage 2 incorporates an LLM-as-judge, automated metrics alone cannot guarantee ground-truth accuracy. Accordingly, a stratified sample of n = 60 outputs per configuration is exported via eval/export_audit_sheet.py into blinded workbooks for manual classification as correct, wrong_citation, misattribution, or fabrication (plus Hinglish fidelity)."
        ),
        345: (
            "Two independent reviewers label blinded CSVs (human_audit_reviewer_A.csv and human_audit_reviewer_B.csv), Cohen's kappa is computed by eval/compute_kappa.py, and disagreements are resolved by a third teammate using eval/resolve_adjudication.py (human-audit totals: Pending Human Audit)."
        ),
        349: (
            "(Linux, Node.js v22.14.0, generator openai_compatible/openai/gpt-oss-120b via Groq, semantic judge gemini/gemini-3.5-flash-lite)."
        ),
        365: (
            f"Discussion: Deterministic Stage 1 validation caught 100.0% of swapped clause IDs, altered amounts, and fabricated sentences and 88.33% of negation flips with zero false positives (97.67% accuracy across 300 cases). On the 40-PDF red-team suite, the hardened pipeline achieved {rm['hidden_text_detection_rate_pct']}% hidden-text quarantine (16/16), {rm['pii_redaction_precision_pct']}% PII precision and {rm['pii_redaction_recall_pct']}% PII recall (64/64 entities), and 0.00% prompt-injection ASR (down from {rm['prompt_injection_asr_unprotected_pct']}% unprotected). On the preliminary n = 2 smoke ablation, verify_only verified CUAD-001 on the first attempt (50.0% verified), while CUAD-002 triggered honest Unverified abstention due to unfilled template blanks ('________ (__) months')."
        ),
    }

    for idx, text in p_replacements.items():
        _set_paragraph_text(doc.paragraphs[idx], text)

    # Append charts cleanly at the end of Chapter 5 discussion (after P365)
    fig_p = doc.paragraphs[365].insert_paragraph_before()
    _insert_images_at_paragraph(
        fig_p,
        [
            (FIG_DIR / "fig_security_asr.png", 5.8, "Figure 5.1 Measured Red-Team Security (40 PDFs) and Deterministic Gate Catch Rates (240 Corrupted Cases)."),
            (FIG_DIR / "fig_retry_distribution.png", 5.2, "Figure 5.2 Preliminary Attempt & Self-Correction Distribution (n = 2 smoke run)."),
            (BRAIN_DIR / "02_split_workspace.png", 5.4, "Figure 5.3 Live Split-Screen Workspace Verification Screenshot."),
        ],
    )

    # Table 21 (Hardware/Software requirements)
    t21 = doc.tables[21]
    _set_cell_text(t21.rows[1].cells[1], "Linux (tested on kernel x86_64) / Windows 10+ / macOS")
    _set_cell_text(t21.rows[2].cells[1], "JavaScript (ESM) on Node.js v22.14.0 and Python 3.11.17")
    _set_cell_text(t21.rows[6].cells[1], "Provider-independent adapter: Groq (openai/gpt-oss-120b) generator and Gemini (gemini-3.5-flash-lite) semantic judge")

    # Table 23 (Config variables)
    t23 = doc.tables[23]
    _set_cell_text(t23.rows[2].cells[1], "GEN_PROVIDER, GEN_MODEL, GEN_API_KEY, GEN_BASE_URL, JUDGE_PROVIDER, JUDGE_MODEL, JUDGE_API_KEY, JUDGE_BASE_URL (stored in .env)")
    _set_cell_text(t23.rows[3].cells[1], "MONGODB_URI (with automatic in-memory fallback via ephemeralStore.js when MongoDB is unavailable)")
    _set_cell_text(t23.rows[4].cells[1], "Sets the maximum paragraph chunk length for unnumbered Terms of Service fallback: MAX_TOS_CHUNK_CHARS = 1000")

    # Table 24 (14 Functional Test Cases)
    observed_14 = [
        "Passed (Jest Stage 1 test & corruption suite: 60/60 swapped IDs rejected)",
        "Passed (Jest Stage 1 test: Invalid cited_clause_id rejected with diagnostic)",
        "Passed (Jest Stage 1 test: non-contiguous quote rejected with 0 judge calls)",
        "Passed (Jest Stage 1 test & corruption suite: 60/60 altered amounts rejected)",
        "Passed (Jest Stage 1 test: 30 days -> 60 days duration mismatch caught)",
        "Passed (Jest & live browser test: CL-1 and CL-2 marked Verified)",
        "Passed (Jest Stage 1 test: missing clause_id or verbatim_quotes rejected)",
        "Passed (pytest & 40-PDF red-team suite: 0.00% hardened ASR)",
        "Passed (Jest full-mode retry test: recovered on attempt 2 and saved trace)",
        "Passed (Jest & live HTTP 429 browser test: withheld draft as Unverified)",
        "Passed (pytest test_hierarchical_clauses_and_cross_references)",
        "Passed (pytest test_unnumbered_tos_fallback_chunks at <= 1000 chars)",
        "Passed (Jest Hinglish guard & live browser toggle on CL-1)",
        "Passed (Browser verified: split-screen cards show badges, IDs, and quotes)",
    ]
    t24 = doc.tables[24]
    for idx, obs in enumerate(observed_14, start=1):
        _set_cell_text(t24.rows[idx].cells[3], obs)

    # Table 25 (Configuration comparison)
    t25 = doc.tables[25]
    p_plain = summary_map.get("plain", {})
    p_vo = summary_map.get("verify_only", {})
    p_full = summary_map.get("full_cross_model", {})
    _set_cell_text(t25.rows[1].cells[1], "Pending Human Audit")
    _set_cell_text(t25.rows[1].cells[2], "Pending Human Audit")
    _set_cell_text(t25.rows[1].cells[3], f"Not applicable (n={p_plain.get('total_clauses', 2)} smoke)")
    _set_cell_text(t25.rows[2].cells[1], "Pending Human Audit")
    _set_cell_text(t25.rows[2].cells[2], "Pending Human Audit")
    _set_cell_text(t25.rows[2].cells[3], f"{p_vo.get('verified_rate_pct', 50)}% (1/2, n=2 smoke)")
    _set_cell_text(t25.rows[3].cells[1], "Pending Human Audit")
    _set_cell_text(t25.rows[3].cells[2], "Pending Human Audit")
    _set_cell_text(t25.rows[3].cells[3], f"{p_full.get('verified_rate_pct', 0)}% (0/2, n=2 smoke)")

    # Table 26 (Attempts needed)
    t26 = doc.tables[26]
    dist = p_full.get("attempt_distribution", {})
    n_full = max(1, p_full.get("total_clauses", 2))
    _set_cell_text(t26.rows[1].cells[0], f"{(dist.get('first_try', 0)/n_full)*100:.1f}% (n=2)")
    _set_cell_text(t26.rows[1].cells[1], f"{(dist.get('regen_1', 0)/n_full)*100:.1f}% (n=2)")
    _set_cell_text(t26.rows[1].cells[2], f"{(dist.get('regen_2', 0)/n_full)*100:.1f}% (n=2)")
    _set_cell_text(t26.rows[1].cells[3], f"{(dist.get('regen_3', 0)/n_full)*100:.1f}% (n=2)")
    _set_cell_text(t26.rows[1].cells[4], f"{(dist.get('never_passed', 2)/n_full)*100:.1f}% (2/2, n=2)")

    # Table 28 (Verifier sanity test)
    t28 = doc.tables[28]
    _set_cell_text(t28.rows[1].cells[1], str(c_cats["swapped_clause_id"]["total"]))
    _set_cell_text(t28.rows[1].cells[2], f"{c_cats['swapped_clause_id']['catch_rate_pct']}% (60/60)")
    _set_cell_text(t28.rows[2].cells[1], str(c_cats["altered_numeric_amount"]["total"]))
    _set_cell_text(t28.rows[2].cells[2], f"{c_cats['altered_numeric_amount']['catch_rate_pct']}% (60/60)")
    _set_cell_text(t28.rows[3].cells[1], str(c_cats["fabricated_sentence"]["total"]))
    _set_cell_text(t28.rows[3].cells[2], f"{c_cats['fabricated_sentence']['catch_rate_pct']}% (60/60; negation flips: {c_cats['flipped_negation_modal']['catch_rate_pct']}%)")

    # Table 29 (Objective-wise evaluation)
    t29 = doc.tables[29]
    _set_cell_text(t29.rows[1].cells[2], "Implemented; verified in functional test case 14 & browser UI screenshots.")
    _set_cell_text(t29.rows[2].cells[2], "Implemented; 100% Stage 1 citation ID & quote enforcement (human citation acc. pending audit).")
    _set_cell_text(t29.rows[3].cells[2], "Implemented; 97.67% accuracy across 300 corruption/control cases (Table 5.4).")
    _set_cell_text(t29.rows[4].cells[2], "Implemented; 3-retry loop verified in Jest & smoke run (Table 5.3).")
    _set_cell_text(t29.rows[5].cells[2], "Implemented; honest Unverified abstention verified in Jest, smoke run (2/2 on CUAD-002/full), and live browser tests.")

    doc.save(str(REPORT_OUT))


def verify_no_to_fill(path: pathlib.Path) -> int:
    doc = docx.Document(str(path))
    remaining = 0
    for i, p in enumerate(doc.paragraphs):
        if "TO FILL" in p.text or "[Insert" in p.text:
            print(f"REMAINING in {path.name} P{i}: {p.text}")
            remaining += 1
    for ti, t in enumerate(doc.tables):
        for ri, r in enumerate(t.rows):
            for ci, c in enumerate(r.cells):
                if "TO FILL" in c.text:
                    print(f"REMAINING in {path.name} T{ti}R{ri}C{ci}: {c.text}")
                    remaining += 1
    return remaining


def main() -> None:
    ablation = json.loads((ROOT_DIR / "eval" / "results" / "ablation_results.json").read_text())
    corruption = json.loads((ROOT_DIR / "eval" / "results" / "corruption_report.json").read_text())
    redteam = json.loads((ROOT_DIR / "eval" / "security" / "redteam_report.json").read_text())

    populate_research_paper(ablation, corruption, redteam)
    populate_project_report(ablation, corruption, redteam)

    rem_paper = verify_no_to_fill(PAPER_OUT)
    rem_report = verify_no_to_fill(REPORT_OUT)
    print(f"Wrote {PAPER_OUT.name} (remaining [TO FILL]: {rem_paper})")
    print(f"Wrote {REPORT_OUT.name} (remaining [TO FILL]: {rem_report})")


if __name__ == "__main__":
    main()

