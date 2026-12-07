# Chapter 1: Introduction

## 1.1 Preliminaries

### 1.1.1 Introduction
Everyday financial, housing, and digital transactions rely on binding legal agreements—residential rent and leave-and-license contracts, banking and Unified Payments Interface (UPI) disclosures, health insurance policy wordings, and mobile application Terms of Service (ToS). Written in dense legal terminology with nested conditional clauses, cross-references (`"subject to Clause 4.2"`), and statutory exceptions, these contracts are routinely signed or accepted unread by non-lawyers.

Large Language Models (LLMs) offer rapid translation of legalese into plain language, yet unguarded generative pipelines are unsafe for legal comprehension. When an LLM omits a `"shall not"` prohibition, misquotes a notice window (`30 days` rewritten as `60 days`), swaps a monetary penalty (`Rs. 5,000` altered to `Rs. 9,000`), or obeys hidden prompt-injection instructions embedded inside an uploaded PDF, the resulting fluent summary actively misleads the user. Furthermore, sending unredacted Indian rental or banking contracts directly to third-party LLM APIs exposes Aadhaar numbers, Permanent Account Numbers (PAN), bank account numbers, IFSC codes, phone numbers, and residential addresses.

This project addresses both reliability and security simultaneously by combining **local pre-egress sanitization**, **span-grounded generation**, **two-stage hybrid verification**, **bounded self-correction with honest abstention**, and a **post-verification Roman-script Hinglish layer**.

### 1.1.2 Scope of the Project
The system is designed as a modular four-part monorepo:
1. **`nlp-service/` (Python FastAPI):** Magic-byte and encryption intake validation, PyMuPDF/DOCX adversarial hidden-text scanning and quarantine, layout- and table-aware parsing, hierarchical clause segmentation with cross-reference extraction, and local Indian PII tokenization.
2. **`server/` (Node.js + Express + MongoDB):** Security middleware (Helmet CSP, strict Origin checks, rate limiting), provider-independent generator/judge LLM adapters (`openai`, `gemini`, `openai_compatible`), span-grounded simplification, Stage 1 deterministic gate, Stage 2 cross-model semantic judge, 3-retry self-correction loop, Hinglish invariant guard, and optional zero-retention persistence.
3. **`client/` (React + Vite + Tailwind CSS):** Classic uncluttered white-background workspace featuring a drag-and-drop uploader, Pre-Analysis Security & PII Summary drawer, interactive split-screen clause highlighting, verification audit trails, guarded English/Hinglish toggle, and A4 print reporting with strict plain-text AI rendering.
4. **`eval/` (Evaluation & Red-Team Harness):** Reproducible 150-clause sampling across CUAD, ContractNLI, and 20 scrubbed Indian consumer documents, 4-way ablation benchmarking, 240-case synthetic verifier corruption tests, 40-PDF red-team security testing, and blinded two-reviewer + 3rd-adjudicator human audit scripts.

The system assists consumer comprehension and clause verification; it does **not** perform legal validity assessment or constitute formal legal advice.

---

## 1.2 Problem Analysis

### 1.2.1 Overview of Everyday Legal Complexity & LLM Risks
Consumer legal documents exhibit three structural challenges that defeat naive LLM summarization:
1. **Cross-clause dependencies:** Obligations in Clause 1 frequently depend on limits or penalties defined in Clause 2 or Schedule A. Summarizing one clause in isolation yields incomplete or misleading explanations.
2. **Numeric and polarity fragility:** Legal liability hinges on exact figures (`Rs. 25,000`, `5%`, `11 months`) and deontic modals (`shall not`, `must`, `without`, `unless`). A single-word modal flip reverses legal meaning while maintaining grammatical fluency.
3. **Adversarial document & privacy surface:** Uploaded PDFs and DOCX files are untrusted inputs capable of carrying white-on-white text, `< 4pt` microtext, off-page text spans, or subtle assistant-targeted directives alongside sensitive personal identifiers.

### 1.2.2 Problem Statement
Existing consumer legal tools either generate fluent plain-English summaries with zero factual verification against source clauses, or focus exclusively on case-law citation graphs without addressing everyday consumer contracts, Indian PII redaction, or adversarial document injections. There is a clear need for an end-to-end architecture that:
- Sanitizes untrusted PDF/DOCX uploads and masks Indian PII locally **before** any external LLM call;
- Enforces verbatim span citations verified deterministically in code before invoking a cross-model semantic judge;
- Repairs failed drafts via targeted diagnostic feedback up to a bounded retry budget, and withholds unverified outputs (`Unverified`) rather than hallucinating;
- Translates only verified English outputs into Roman-script Hinglish with numeric/clause-ID preservation checks.

---

## 1.3 Motivation
Three practical motivations drive this work:
1. **Consumer protection in India:** Millions of tenants, borrowers, policyholders, and digital payment users agree to binding terms containing asymmetric lock-in periods, forfeiture clauses, and high interest penalties.
2. **Accessible bilingual comprehension:** Providing Roman-script Hinglish alongside plain English expands accessibility for Indian readers who prefer conversational Hindi-English phrasing, provided translation occurs *only after* English factual verification.
3. **Defense-in-depth engineering:** Relying solely on an LLM prompt ("do not hallucinate" or "ignore hidden text") fails under adversarial inputs. Combining deterministic code checks, cross-model judging, and strict frontend plain-text rendering provides measurable guarantees.

---

## 1.4 Objectives

### 1.4.1 Objectives of the Project
1. Build a secure `nlp-service/` microservice enforcing magic-byte/encryption validation, PyMuPDF/DOCX hidden-text quarantine, table-aware parsing, hierarchical clause & cross-reference extraction, and local Indian PII tokenization.
2. Design a provider-independent `server/` orchestration pipeline supporting distinct generator and semantic judge models across OpenAI, Gemini, and Groq (`openai_compatible`) APIs, with zero-retention persistence support.
3. Implement a two-stage hybrid verifier combining deterministic code invariants (clause IDs, verbatim quotes, numbers/durations/currency/dates, negation/prohibition polarity) with an isolated cross-model claim-level semantic judge.
4. Implement a bounded self-correction loop (max 3 retries) with honest abstention (`Unverified`) and a post-verification Roman-script Hinglish invariant guard.
5. Deliver a hardened React + Tailwind CSS split-screen UI rendering all LLM text strictly as React text nodes, with interactive quote highlighting, audit trails, and `@media print` A4 reporting.
6. Empirically benchmark the system via deterministic corruption testing (`240` corrupted cases), adversarial PDF red-teaming (`40` PDFs), and a `150`-clause benchmark + blinded human-audit workflow.

### 1.4.2 Organisation of the Report
Chapter 2 reviews existing literature on legal text simplification, citation grounding, and adversarial security. Chapter 3 formulates the data models, system architecture, DFDs, and hybrid verification methodology. Chapter 4 details implementation strategies, algorithms, security hardening, challenges faced, and environment configuration. Chapter 5 presents unit/functional test cases, empirical corruption and red-team results, preliminary ablation outputs, and failure analysis. Chapter 6 concludes the report with limitations and future directions.

