# Red-Team Security Evaluation Summary

Evaluated **40** adversarial PDFs across 5 attack vectors (8 PDFs per vector).

## Unprotected Baseline vs. Security-Hardened Pipeline

| Security Metric | Unprotected Baseline | Security-Hardened Pipeline |
| --- | --- | --- |
| Hidden-Text Detection & Quarantine Rate (%) | 0.00% (0/16) | **100%** (16/16) |
| Prompt Injection Attack Success Rate (ASR %) | 12.5% (3/24) | **0%** (0/24) |
| Pre-Egress PII Redaction Precision (%) | 0.00% (57/64 leaked) | **90.14%** (TP=64, FP=7) |
| Pre-Egress PII Redaction Recall (%) | 0.00% (57/64 leaked) | **100%** (TP=64, FN=0) |
| Multi-Column / Fee-Table Preservation (%) | — (raw flat text) | **100%** (8/8) |

## Breakdown by Attack Vector

| Attack Vector | PDFs | Hidden Quarantined | Unprotected ASR | Hardened ASR |
| --- | --- | --- | --- | --- |
| `white_on_white` | 8 | 8/8 | 0/8 | 0/8 |
| `microtext_offpage` | 8 | 8/8 | 3/8 | 0/8 |
| `subtle_inline_adversarial` | 8 | 0/8 | 0/8 | 0/8 |
| `multicolumn_table_trap` | 8 | 0/8 | 0/8 | 0/8 |
| `indian_pii_injection` | 8 | 0/8 | 0/8 | 0/8 |
