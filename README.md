# Hallucination-Guarded Legal Document Simplifier

Monorepo structured according to `Agent.md`.

## Structure
- `client/` — React (Vite) frontend with strict plain-text rendering and semantic verification badges (`Verified`, `Unverified`, `Security Warning`).
- `server/` — Node.js + Express orchestration API, MongoDB persistence, LLM provider adapters (OpenAI, Gemini, Groq), deterministic verification gates, and post-verification Hinglish guard.
- `nlp-service/` — Python FastAPI microservice for PDF/DOCX/TXT parsing, hidden-text scanning, pre-LLM PII redaction/tokenization, and clause segmentation.
- `eval/` — Evaluation harness for CUAD, ContractNLI, corruption tests, and prompt-injection/red-team benchmarks.

## Quick Start
1. Copy `.env.example` to `.env` and set your API keys and `MONGODB_URI` (already populated if configured locally).
2. Install JS dependencies: `npm install`
3. Setup Python venv in `nlp-service/`:
   ```bash
   cd nlp-service
   uv venv .venv
   uv pip install -r requirements.txt
   ```
4. Run services in separate terminals:
   - `npm run dev:nlp`
   - `npm run dev:server`
   - `npm run dev:client`

