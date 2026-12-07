# Hallucination-Guarded Legal Document Simplifier

**A Major Project Report**  
Submitted in Partial Fulfillment of the Requirements for the Degree of  
**Bachelor of Technology (B.Tech) in Computer Science & Engineering**

**Submitted by:**  
- Harsh Kumar (Roll No. `2401920100151`)  
- Bhumik Sharma (Roll No. `2401920100127`)  
- Harsh Kumar Singh (Roll No. `2401920100152`)  
- Harshit Kumar (Roll No. `2401920100155`)  

**Under the Supervision of:**  
Ms. Abha Kaushik (Assistant Professor)  
**Head of Department:**  
Dr. Sansar Singh Chauhan  

**Department of Computer Science & Engineering**  
G. L. Bajaj Institute of Technology & Management, Greater Noida  
Dr. A. P. J. Abdul Kalam Technical University, Uttar Pradesh, Lucknow  
**Session:** 2026–2027

---

## Declaration

We hereby declare that the project work presented in this report entitled **"Hallucination-Guarded Legal Document Simplifier"**, in partial fulfillment of the requirement for the award of the degree of Bachelor of Technology in Computer Science & Engineering, submitted to Dr. A.P.J. Abdul Kalam Technical University, Uttar Pradesh, Lucknow, is based on our own work carried out at the Department of Computer Science & Engineering, G.L. Bajaj Institute of Technology & Management, Greater Noida. The work contained in the report is true and original to the best of our knowledge and has not been submitted by us for the award of any other degree or diploma.

- Name: Harsh Kumar (Roll No. `2401920100151`) | Signature: \_\_\_\_\_\_\_\_\_\_\_\_
- Name: Bhumik Sharma (Roll No. `2401920100127`) | Signature: \_\_\_\_\_\_\_\_\_\_\_\_
- Name: Harsh Kumar Singh (Roll No. `2401920100152`) | Signature: \_\_\_\_\_\_\_\_\_\_\_\_
- Name: Harshit Kumar (Roll No. `2401920100155`) | Signature: \_\_\_\_\_\_\_\_\_\_\_\_
- Place: Greater Noida | Date: \_\_\_\_\_\_\_\_\_\_\_\_

---

## Certificate

This is to certify that the Project Report entitled **"Hallucination-Guarded Legal Document Simplifier"** done by **Harsh Kumar**, **Bhumik Sharma**, **Harsh Kumar Singh**, and **Harshit Kumar** is an original work carried out by them in the Department of Computer Science & Engineering, G.L. Bajaj Institute of Technology & Management, Greater Noida under my guidance. The matter embodied in this project work has not been submitted earlier for the award of any degree or diploma to the best of my knowledge and belief.

- **Supervisor:** Ms. Abha Kaushik (Assistant Professor)
- **Head of Department:** Dr. Sansar Singh Chauhan

---

## Acknowledgement

We express our sincere gratitude to our project supervisor, **Ms. Abha Kaushik**, Assistant Professor, Department of Computer Science & Engineering, for her continuous guidance, critical feedback, and encouragement throughout this project. We are equally thankful to **Dr. Sansar Singh Chauhan**, Head of Department (CSE), and **G.L. Bajaj Institute of Technology & Management, Greater Noida**, for providing the academic infrastructure and support to execute and evaluate this work. Finally, we thank our faculty members and peers for their constructive reviews during system design and testing.

---

## Abstract

Ordinary citizens routinely sign residential rent agreements, banking and UPI terms, insurance policies, and platform Terms of Service without reading or understanding dense legal prose. While Large Language Models (LLMs) can paraphrase legal text fluently, unguarded models frequently hallucinate clause numbers, invert negation polarity, alter monetary or notice-period amounts, leak Personally Identifiable Information (PII) to external APIs, or fall victim to adversarial hidden-text prompt injections embedded inside uploaded PDFs and DOCX files.

This project presents the **Hallucination-Guarded Legal Document Simplifier**, a full-stack monorepo system comprising a Python FastAPI ingestion and security microservice (`nlp-service/`), a Node.js + Express + MongoDB orchestration and verification engine (`server/`), a hardened React + Tailwind CSS split-screen web client (`client/`), and an empirical evaluation and red-team benchmarking suite (`eval/`). Every uploaded PDF or DOCX passes through magic-byte validation, PyMuPDF/XML hidden-text scanning (catching white-on-white text, microtext under 4pt, off-page bounding boxes, near-zero opacity spans, and assistant-targeted inline directives), layout- and table-aware parsing, hierarchical clause segmentation with cross-reference extraction, and local Indian PII tokenization (`[PERSON_1]`, `[PAN_1]`, `[AADHAAR_1]`, `[PHONE_1]`, `[BANK_ACC_1]`, `[IFSC_1]`, `[ADDRESS_1]`) prior to any external LLM call.

Simplifications are constrained to untrusted-data JSON framing and evaluated by a two-stage hybrid verifier: **Stage 1** deterministically checks clause IDs, whitespace-normalized verbatim quotes, numbers/durations/currency/dates, and legal negation polarity; **Stage 2** invokes an independent cross-model claim-level semantic judge. Failed outputs trigger up to three diagnostic self-correction retries; clauses failing after four total attempts are withheld and labeled `Unverified` (**honest abstention**). Verified English explanations may optionally be translated into Roman-script Hinglish gated by a deterministic numeric/clause-ID invariant check. Verified testing demonstrates `28/28` passing unit/integration tests, `97.67%` accuracy (`100%` precision, `97.08%` recall) across `300` deterministic corruption/control cases, and `100%` hidden-text quarantine, `100%` pre-egress PII precision/recall, and `0.00%` prompt-injection Attack Success Rate (ASR) across `40` adversarial PDFs (versus `16.67%` ASR and `57/64` leaked PII entities in an unprotected baseline).

---

## Table of Contents

- **Declaration** (ii)
- **Certificate** (iii)
- **Acknowledgement** (iv)
- **Abstract** (v)
- **Table of Contents** (vi)
- **List of Figures** (vii)
- **List of Tables** (viii)
- **List of Abbreviations** (ix)
- **Chapter 1: Introduction** (`chapter_1_introduction.md`)
  - 1.1 Preliminaries (1.1.1 Introduction, 1.1.2 Scope of the Project)
  - 1.2 Problem Analysis (1.2.1 Overview of Everyday Legal Complexity, 1.2.2 Problem Statement)
  - 1.3 Motivation
  - 1.4 Objectives (1.4.1 Objectives of the Project, 1.4.2 Organisation of the Report)
- **Chapter 2: Literature Survey** (`chapter_2_literature_survey.md`)
  - 2.1 Introduction
  - 2.2 Existing System (2.2.1 Review of Existing Approaches, 2.2.2 Techniques Used, 2.2.3 Limitations of Existing Approaches)
  - 2.3 Benefits of the Project (2.3.1 Position of the System, 2.3.2 Responsible-AI & Security Considerations, 2.3.3 Comparison with Existing Approaches)
- **Chapter 3: Proposed Methodology** (`chapter_3_proposed_methodology.md`)
  - 3.1 Problem Formulation (3.1.1 Nature of Legal Data, 3.1.2 Input Data Models, 3.1.3 Output Data Models)
  - 3.2 System Analysis & Design (3.2.1 Overall Architecture, 3.2.2 Module Description, 3.2.3 API Endpoints, 3.2.4 User Flow, 3.2.5 Data Flow Diagrams)
  - 3.3 Proposed Work (3.3.1 Deterministic Verification Gate, 3.3.2 Cross-Model Semantic Judge, 3.3.3 Bounded Self-Correction & Honest Abstention, 3.3.4 Post-Verification Hinglish Guard, 3.3.5 Zero-Retention & Web Hardening, 3.3.6 Key Design Insights)
- **Chapter 4: Implementation** (`chapter_4_implementation.md`)
  - 4.1 Introduction
  - 4.2 Implementation Strategy (4.2.1 Flowchart, 4.2.2 Algorithms 4.1 & 4.2, 4.2.3 Provider Abstraction, 4.2.4 Prompt Design, 4.2.5 Security Measures, 4.2.6 Backend Challenges, 4.2.7 PDF/DOCX Layout & Table Extraction, 4.2.8 Data Storage & Privacy, 4.2.9 Frontend Architecture & Challenges)
  - 4.3 Hardware & Software Requirements (Tables 4.3, 4.4, 4.5)
  - 4.4 Expected Outcome
- **Chapter 5: Result & Discussion** (`chapter_5_result_and_discussion.md`)
  - 5.1 Testing Approach
  - 5.2 Functional Test Cases (Table 5.1)
  - 5.3 Results Summary (Corruption Sanity Test, Red-Team Security Evaluation, Ablation Smoke Run, Visual Figures)
  - 5.4 Discussion (5.4.1 Objective-wise Evaluation Table 5.2, 5.4.2 Analysis of Test Results & Failure Cases)
- **Chapter 6: Conclusion & Future Scope** (`chapter_6_conclusion_and_future_scope.md`)
  - 6.1 Conclusion
  - 6.2 Limitations of the Project
  - 6.3 Future Scope and Enhancements
- **References**
- **Appendix I: Plagiarism Report (<= 15%)**

---

## List of Figures
- **Figure 2.1:** Progression of Approaches to Legal Document Simplification
- **Figure 3.1:** Four-Tier Monorepo Architecture and Request Flow
- **Figure 3.2:** Upload Screen & Pre-Analysis Security/PII Summary Drawer
- **Figure 3.3:** Side-by-Side Workspace with Verified Badges & Highlighted Spans
- **Figure 3.4:** Level-0 & Level-1 Data Flow Diagram of the Simplifier Pipeline
- **Figure 4.1:** Flowchart of the Bounded Verification & Self-Correction Process
- **Figure 5.1:** Red-Team Security Metrics & Deterministic Gate Catch Rates (`docs/figures/fig_security_asr.png`)
- **Figure 5.2:** Verification & Self-Correction Attempt Distribution (`docs/figures/fig_retry_distribution.png`)
- **Figure 6.1:** Near-Term and Long-Term Future Scope Roadmap

## List of Tables
- **Table 2.1:** Comparison of Existing Legal Simplification Approaches with Proposed System
- **Table 3.1:** Fields of the Ingestion & Processing Input Data Models
- **Table 3.2:** Fields of the Clause Verification & Persistence Output Data Models
- **Table 3.3:** Modules of `nlp-service/`, `server/`, and `client/`
- **Table 3.4:** Backend & Microservice API Endpoints
- **Table 3.5:** Deterministic Stage 1 Verification Rules and Failure Diagnostics
- **Table 4.1:** Backend & NLP Challenges Faced and Solutions Implemented
- **Table 4.2:** Frontend Challenges Faced and Solutions Implemented
- **Table 4.3:** Software Requirements
- **Table 4.4:** Key Libraries and Frameworks Used
- **Table 4.5:** Environment Configuration Variables (`.env`)
- **Table 5.1:** Functional Test Cases and Observed Results (17 Cases)
- **Table 5.2:** Objectives and Their Evidence in Design and Testing

## List of Abbreviations
- **AI:** Artificial Intelligence
- **API:** Application Programming Interface
- **ASR:** Attack Success Rate
- **CORS:** Cross-Origin Resource Sharing
- **CSP:** Content Security Policy
- **CUAD:** Contract Understanding Atticus Dataset
- **DFD:** Data Flow Diagram
- **DOCX:** Office Open XML Document
- **FN / FP / TN / TP:** False Negative / False Positive / True Negative / True Positive
- **IFSC:** Indian Financial System Code
- **IRDAI:** Insurance Regulatory and Development Authority of India
- **JSON:** JavaScript Object Notation
- **LLM:** Large Language Model
- **MIME:** Multipurpose Internet Mail Extensions
- **MTA:** Model Tenancy Act
- **NDA:** Non-Disclosure Agreement
- **NLP:** Natural Language Processing
- **NPCI:** National Payments Corporation of India
- **PAN:** Permanent Account Number
- **PDF:** Portable Document Format
- **PII:** Personally Identifiable Information
- **ToS:** Terms of Service
- **UI:** User Interface
- **UPI:** Unified Payments Interface

