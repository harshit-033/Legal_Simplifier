# Human Audit & Inter-Annotator Agreement Guide

## Step 1: Generate Full Ablation & Blinded Audit Workbooks
If you have only run the 2-clause smoke check so far, run the full 150-clause ablation and export `n=60` stratified samples per configuration:

```bash
node eval/run_ablation.js --reset
nlp-service/.venv/bin/python eval/export_audit_sheet.py --per-config 60
```

This creates two identical blinded files (configuration names stripped, randomized behind `sample_id`):
- `eval/human_audit_reviewer_A.csv` (Teammate 1)
- `eval/human_audit_reviewer_B.csv` (Teammate 2)

Do **not** open `eval/audit_key.json` until annotation is complete.

---

## Step 2: Independent Annotation Rubric
Teammate 1 and Teammate 2 annotate their CSVs **independently** without seeing each other's labels:

### `label_correctness` (choose exactly one)
- `correct`: Explanation accurately reflects the `source_clause`, preserves all numbers/dates/currencies/negations, and `cited_id` + `quote` faithfully support it (or, for withheld `Unverified` rows where `explanation` is blank, verify abstention was appropriate).
- `wrong_citation`: Cited clause ID or verbatim quote does not support the explanation.
- `misattribution`: Misstates party obligations, reverses negation/modal polarity, or alters a number/duration/currency amount.
- `fabrication`: Introduces claims, conditions, or fees absent from the `source_clause`.

### `hinglish_accurate` (choose `yes` or `no`)
- `yes`: Roman-script Hinglish accurately conveys the English explanation with all numbers, dates, and clause IDs intact.
- `no`: Contains Devanagari script, mistranslates obligations, or drops/alters numbers, dates, or clause IDs (leave blank if `hinglish_output` is empty).

---

## Step 3: Compute Cohen's Kappa & Resolve Disagreements (3rd Teammate)
1. Compute initial agreement and metrics:
   ```bash
   nlp-service/.venv/bin/python eval/compute_kappa.py
   ```
2. Export disagreements for the 3rd teammate to adjudicate:
   ```bash
   nlp-service/.venv/bin/python eval/resolve_adjudication.py --export-disagreements
   ```
3. After the 3rd teammate fills `adjudicated_label` and `adjudicated_hinglish` in `eval/human_audit_adjudicator.csv`, compute final post-adjudication metrics:
   ```bash
   nlp-service/.venv/bin/python eval/resolve_adjudication.py --finalize
   ```

