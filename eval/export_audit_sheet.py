"""Exports blinded stratified human-audit CSV workbooks for Reviewer A and Reviewer B."""

import argparse
import csv
import json
import pathlib
import random
from collections import defaultdict
from typing import Any, Dict, List

EVAL_DIR = pathlib.Path(__file__).resolve().parent
DEFAULT_INPUT = EVAL_DIR / "results" / "ablation_results.json"
REVIEWER_A_CSV = EVAL_DIR / "human_audit_reviewer_A.csv"
REVIEWER_B_CSV = EVAL_DIR / "human_audit_reviewer_B.csv"
AUDIT_KEY_PATH = EVAL_DIR / "audit_key.json"

COLUMNS = [
    "sample_id",
    "source_clause",
    "explanation",
    "cited_id",
    "quote",
    "hinglish_output",
    "label_correctness",
    "hinglish_accurate",
]


def stratified_sample_by_dataset(rows: List[Dict[str, Any]], n: int, rng: random.Random) -> List[Dict[str, Any]]:
    if len(rows) <= n:
        copy = list(rows)
        rng.shuffle(copy)
        return copy

    by_dataset: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for r in rows:
        by_dataset[r.get("dataset", "unknown")].append(r)

    for bucket in by_dataset.values():
        rng.shuffle(bucket)

    selected: List[Dict[str, Any]] = []
    datasets = sorted(by_dataset.keys())
    per_ds = max(1, n // max(1, len(datasets)))

    for ds in datasets:
        take = by_dataset[ds][:per_ds]
        selected.extend(take)
        by_dataset[ds] = by_dataset[ds][per_ds:]

    leftover = [item for ds in datasets for item in by_dataset[ds]]
    rng.shuffle(leftover)
    selected.extend(leftover[: max(0, n - len(selected))])
    return selected[:n]


def main() -> None:
    parser = argparse.ArgumentParser(description="Export blinded human annotation CSVs.")
    parser.add_argument("--input", type=pathlib.Path, default=DEFAULT_INPUT)
    parser.add_argument("--per-config", type=int, default=60)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    if not args.input.exists():
        raise FileNotFoundError(f"Ablation results not found at {args.input}. Run run_ablation.js first.")

    data = json.loads(args.input.read_text(encoding="utf-8"))
    records = data.get("records", [])
    rng = random.Random(args.seed)

    by_config: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for rec in records:
        by_config[rec["config"]].append(rec)

    sampled_all: List[Dict[str, Any]] = []
    for cfg in sorted(by_config.keys()):
        sampled_all.extend(stratified_sample_by_dataset(by_config[cfg], args.per_config, rng))

    rng.shuffle(sampled_all)

    audit_key: Dict[str, Dict[str, Any]] = {}
    csv_rows: List[List[str]] = []

    for idx, rec in enumerate(sampled_all, start=1):
        sample_id = f"AUD-{idx:04d}"
        audit_key[sample_id] = {
            "config": rec["config"],
            "benchmark_id": rec.get("benchmark_id"),
            "dataset": rec.get("dataset"),
            "final_status": rec.get("final_status"),
        }
        csv_rows.append(
            [
                sample_id,
                rec.get("source_clause", ""),
                rec.get("explanation", ""),
                rec.get("cited_id", ""),
                rec.get("quote", ""),
                rec.get("hinglish_output", ""),
                "",  # label_correctness: correct | wrong_citation | misattribution | fabrication
                "",  # hinglish_accurate: yes | no
            ]
        )

    for out_csv in (REVIEWER_A_CSV, REVIEWER_B_CSV):
        with out_csv.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.writer(fh)
            writer.writerow(COLUMNS)
            writer.writerows(csv_rows)

    AUDIT_KEY_PATH.write_text(json.dumps(audit_key, indent=2), encoding="utf-8")
    print(
        f"Exported {len(csv_rows)} blinded rows to {REVIEWER_A_CSV.name} & {REVIEWER_B_CSV.name} "
        f"(key: {AUDIT_KEY_PATH.name})"
    )


if __name__ == "__main__":
    main()

