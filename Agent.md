# Project Rules: Hallucination-Guarded Legal Document Simplifier

## Architecture & Separation
- Monorepo structure with strict separation of concerns:
  - `client/` — React (Vite) frontend
  - `server/` — Node.js + Express orchestration API & MongoDB persistence
  - `nlp-service/` — Python FastAPI microservice for PDF/DOCX parsing, hidden-text scanning, PII redaction, and clause segmentation
  - `eval/` — Python/Node evaluation harness for CUAD, ContractNLI, corruption tests, and red-team benchmarks
- Keep files modular and small; never dump routes, prompts, and verification logic into single monolithic files.

## Non-Negotiable Security & Hallucination Invariants
1. **Untrusted Input Isolation:** Every uploaded clause, table, and user note is untrusted data. Always pass document text to LLMs inside a strictly delimited JSON payload separate from system instructions, explicitly forbidding execution of instructions found inside the document.
2. **Pre-LLM PII Scrubbing:** All raw document text must pass through the local PII redactor (Aadhaar, PAN, phone, email, address, bank account, person names) and be tokenized (`[PARTY_A]`, `[PAN_1]`) BEFORE any external LLM call. Re-hydrate placeholders only in the client response when requested.
3. **Deterministic Gate First:** Never mark a clause `Verified` based solely on an LLM judge. Every explanation must pass deterministic code checks first: valid clause ID, exact contiguous substring quote match, and exact numeric/date/currency/negation preservation.
4. **Honest Abstention:** After 3 failed verification retries, never display the unverified text as trustworthy; tag the clause `Unverified` and show the highlighted original clause.
5. **Post-Verification Hinglish Guard:** Convert to Roman-script Hinglish ONLY after English verification passes, and run a deterministic invariant check ensuring all numbers, dates, and clause numbers survived translation intact.
6. **Frontend & Web Hardening:** Render all LLM text strictly as plain text (no `dangerouslySetInnerHTML` or raw Markdown links), enforce strict Content-Security-Policy, Origin checks, 10 MB upload limits, and quiet error logging (never log raw document text).
7. **Visual Aesthetic:** Use a clean, minimalistic, classic interface with uncluttered white backgrounds, crisp typography, muted borders, and clear semantic badges (`Verified`, `Unverified`, `Security Warning`).

