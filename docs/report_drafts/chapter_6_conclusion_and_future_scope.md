# Chapter 6: Conclusion & Future Scope

## 6.1 Conclusion
This project designed, implemented, and empirically tested the **Hallucination-Guarded Legal Document Simplifier** to make consumer contracts understandable without sacrificing factual fidelity, user privacy, or prompt-injection resilience. By pairing a dedicated Python FastAPI ingestion and security microservice (`nlp-service/`) with a Node.js + Express + MongoDB orchestration engine (`server/`) and a hardened plain-text React interface (`client/`), the system enforces strict defense-in-depth at every boundary.

Rather than trusting unverified LLM outputs or relying solely on an LLM self-judge, every candidate explanation passes through deterministic Stage 1 code gates (validating clause IDs, whitespace-normalized verbatim quotes, numbers, durations, currencies, dates, and negation/prohibition polarity) before reaching an independent cross-model Stage 2 semantic judge. Up to three diagnostic self-correction retries allow recoverable drafts to self-heal, while persistent failures trigger **honest abstention** (`Unverified`) so misleading drafts are never shown as trustworthy.

Empirical verification confirmed `28/28` passing unit and integration tests, `97.67%` accuracy (`100%` precision, `97.08%` recall) across `300` deterministic corruption/control cases, and `100%` hidden-text quarantine, `100%` pre-egress Indian PII precision and recall, and `0.00%` prompt-injection ASR across `40` adversarial PDFs (compared to `16.67%` ASR and `57/64` leaked PII entities in an unprotected baseline).

---

## 6.2 Limitations of the Project
1. **Incomplete Full-Scale Human Audit (`kappa_summary.json`):** While the `150`-clause benchmark, blinded audit export, and Cohen's $\kappa$ / 3rd-teammate adjudication tooling are built and smoke-tested, full `N = 150` ablation execution and two-reviewer manual annotation remain to be completed by the team.
2. **Stage 1 Blind Spots on Unquoted Paraphrased Negations:** Pure regex/count checks caught `88.33%` (`53/60`) of synthetic negation/modal flips; subtle semantic reversals without numeric changes depend on Stage 2 judge accuracy.
3. **Subtle Inline Directive Coverage:** Regex-based inline directive stripping caught `5/8` (`62.5%`) subtle inline adversarial templates; novel phrasing bypassing pre-filtering still relies on the hybrid verifier abstaining (`Unverified`) rather than auto-repairing the clause.
4. **OCR / Scanned Image PDFs:** The current PyMuPDF pipeline targets digitally born PDFs and DOCX documents; scanned image-only PDFs require an upstream local OCR stage.
5. **Regional Language Scope:** Post-verification translation currently supports Roman-script Hinglish rather than Devanagari Hindi or other Indian constitutional languages.
6. **Advisory Boundary:** Verification guarantees faithfulness to the uploaded clause text—it does not evaluate statutory enforceability under Indian contract law or replace legal counsel.

---

## 6.3 Future Scope and Enhancements (**Figure 6.1**)
1. **Near-Term:**
   - Complete the full `N = 150` 4-way ablation across `CUAD`, `ContractNLI`, and the `20` Indian consumer documents, and finalize two-reviewer + 3rd-adjudicator human annotations for `fig_hallucination_comparison.png`.
   - Expand `SUBTLE_INLINE_DIRECTIVE_RE` / lightweight local classifier detection for non-standard inline prompt injections.
2. **Next Phase:**
   - Integrate local Tesseract/PaddleOCR fallback in `nlp-service/` for scanned Indian stamp-paper rent agreements and physical policy scans.
   - Conduct a controlled user study measuring comprehension speed and calibration of trust badges (`Verified`, `Unverified`, `Security Warning`).
3. **Long-Term:**
   - Extend post-verification invariant-checked translation to regional scripts (Hindi, Marathi, Tamil, Bengali, Telugu).
   - Add multi-user authentication, role-based access control, and legal-expert-reviewed clause risk flagging for Indian statutory caps (e.g., Model Tenancy Act deposit limits).

---

## References
- `[1]` M. D. Rabbani, S. Roy, S. Mitra, and T. Saha, “‘Decode the Law’: Towards legal text simplification with large language models,” in *Proc. LREC*, May 2026, pp. 631–641.
- `[2]` I. Gallegos and K. George, “The Right to Remain Plain: Summarization and simplification of legal documents,” Stanford CS224N Project Report.
- `[3]` G. Moro, L. D. M. Magnani, and L. Ragazzi, “Legal lay summarization: Exploring methods and data generation with large language models,” *Artif. Intell. Rev.*, vol. 59, no. 1, 2026.
- `[4]` V.-T. Le, “From benchmarking to reasoning: A dual-aspect, large-scale evaluation of LLMs on Vietnamese legal text,” *arXiv:2604.16270*, Apr. 2026.
- `[5]` V. Ovcharov, “Citation grounding: Detecting and reducing LLM citation hallucinations via legal citation graphs,” *arXiv:2606.00898*, May 2026.
- `[6]` LangChain, “LangGraph documentation,” https://langchain-ai.github.io/langgraph/
- `[7]` React Documentation, https://react.dev
- `[8]` Express Documentation, https://expressjs.com
- `[9]` MongoDB Documentation, https://www.mongodb.com/docs/
- `[10]` D. Hendrycks, C. Burns, A. Chen, and S. Ball, “CUAD: An expert-annotated NLP dataset for legal contract review,” *NeurIPS Datasets and Benchmarks*, 2021.
- `[11]` Y. Koreeda and C. D. Manning, “ContractNLI: A dataset for document-level natural language inference for contracts,” *Findings of EMNLP*, 2021.

---

## Appendix I: Plagiarism Report (<= 15%)
*(Placeholder for institutional Turnitin / DrillBit similarity report upon final DOCX compilation.)*

