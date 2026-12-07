# Chapter 2: Literature Survey

## 2.1 Introduction
Automating the simplification and verification of legal documents sits at the intersection of two largely separate research areas: **legal lay summarization / text simplification** and **citation grounding / hallucination detection**. This chapter surveys existing work across both streams, identifies key methodological gaps when applied to consumer contracts and adversarial documents, and positions the proposed system.

---

## 2.2 Existing System

### 2.2.1 Review of Existing Approaches
1. **Prompt-Only & Seq2Seq Legal Simplification:** Recent benchmarks such as *Decode the Law* (SIMPLE-LAW, 6,000+ aligned pairs) [1] and *LegalEase* [3] evaluate LLMs and sequence-to-sequence models on translating legal passages into lay English. Similarly, Gallegos and George [2] fine-tuned `BART-large-cnn` on legal summarization, explicitly noting persistent reliability and factual drift risks. Domain-specific studies such as Le [4] further demonstrate that LLM fluency on legal text does not guarantee legal fidelity across jurisdictional nuances.
2. **Legal Citation Graph Grounding:** Citation-grounding frameworks such as Ovcharov [5] verify whether legal references map to authentic case-law or statutory nodes using citation graphs. However, such approaches target judicial opinions and statutory hierarchies rather than internal clause-to-clause cross-references (`"subject to Clause 2"`) within private contracts or consumer Terms of Service.
3. **Standard Legal Benchmarks:** Hendrycks et al. introduced **CUAD** (510 expert-annotated commercial contracts across 41 clause categories under CC BY 4.0) [10], while Koreeda and Manning introduced **ContractNLI** (607 Non-Disclosure Agreements annotated with character-level evidence spans for hypothesis entailment) [11]. Neither benchmark natively covers Indian consumer contracts, PII redaction, or adversarial hidden-text PDF attacks.

### 2.2.2 Techniques Used in Existing Systems
Existing pipelines predominantly rely on:
- Naive PDF text extraction (`pdftotext` or flat page dumps) that flattens multi-column layouts and fee tables out of order and ingests invisible white-on-white or microtext spans verbatim;
- Single-pass LLM prompting without structured verbatim-quote constraints;
- Optional single-model self-reflection without deterministic numeric, currency, or negation verification;
- Direct client rendering of Markdown/HTML outputs without strict XSS isolation.

### 2.2.3 Limitations of Existing Approaches
1. **Unverified fluency:** Plain prompting produces readable prose that can silently mutate numbers (`30` → `60`), drop negations (`shall not` → `may`), or cite wrong clause numbers.
2. **Single-stage verify-only dead ends:** Systems that detect errors without guided regeneration leave users without explanations even when a minor phrasing or quote correction would resolve the error.
3. **Cross-reference blindness:** Summarizing a clause in isolation misses exceptions located in referenced clauses or fee schedules.
4. **Lack of pre-egress privacy and injection defense:** Raw contracts containing PAN, Aadhaar, and bank details are transmitted directly to external APIs, while hidden PDF text can hijack model behavior.
5. **Post-hoc bilingual risk:** Translating directly into regional languages or Hinglish without invariant checks risks silent numeric drift.

---

## 2.3 Benefits of the Project

### 2.3.1 Position of the Proposed System
Our system bridges **readability-focused legal simplification** and **deterministic + semantic citation verification**. Rather than trusting an LLM judge alone, code invariants gate every candidate explanation first, followed by an independent cross-model semantic judge and bounded diagnostic regeneration.

### 2.3.2 Responsible-AI & Security Considerations
- **Pre-LLM PII Scrubbing:** Sensitive Indian identifiers are masked locally before any external network egress.
- **Honest Abstention:** When verification fails after three retries, the unverified draft is withheld and tagged `Unverified` rather than presented as trustworthy.
- **Zero-Retention Option:** Documents processed under Zero-Retention Privacy Mode persist only anonymized summary counts in MongoDB, keeping clause text strictly in ephemeral memory.
- **Plain-Text Frontend Hardening:** Eliminating `dangerouslySetInnerHTML` and LLM-injected hyperlinks prevents Markdown/HTML injection in the browser.

### 2.3.3 Comparison of Existing Approaches with Proposed System

**Table 2.1 Comparison of Existing Approaches with Proposed System**

| Approach | Main Strength | Limitation | Response of Proposed System |
| --- | --- | --- | --- |
| Plain LLM Simplification | Fast, fluent lay-English output | No quote grounding, numeric checks, or injection defense | Enforces untrusted JSON isolation, verbatim quotes, and 2-stage verification |
| Fine-Tuned Seq2Seq (e.g., BART) [2] | Low inference cost and concise summaries | No clause citations; documented factual reliability gaps | Uses span-grounded citations checked against exact source substrings |
| Case-Law Citation Graphs [5] | Verifies statutory/precedent authenticity | Targets court opinions, not consumer contract cross-references | Resolves internal contract `cross_references[]` and fee tables |
| Verify-Only Pipelines | Flags unsupported or mis-cited drafts | Offers no recovery path, increasing abstention rate | Runs a bounded 3-retry self-correction loop with Stage 1/2 diagnostics |
| **Proposed System** | **Cite, verify, regenerate, abstain honestly, and sanitize PII/PDFs** | **Added latency/API cost from retries; Stage 2 relies on judge accuracy** | **Combines deterministic code gates + cross-model judge + human audit harness** |

**Figure 2.1 Progression of Approaches to Legal Document Simplification** *(Conceptual Progression)*:
`Unverified Seq2Seq / Plain Prompting` → `Single-Pass Citation Prompting` → `Verify-Only Flagging` → **`Proposed Hardened System (Local PII/Hidden-Text Quarantine + Span Grounding + 2-Stage Hybrid Gate + Bounded Regeneration + Guarded Hinglish)`**.

