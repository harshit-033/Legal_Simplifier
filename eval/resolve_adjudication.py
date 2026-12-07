"""3rd-teammate adjudication helper for resolving Reviewer A vs. Reviewer B disagreements."""

import argparse
import csv
import json
import pathlib
from collections import defaultdict
from typing import Dict, List

EVAL_DIR = pathlib.Path(__file__).resolve().parent
DEFAULT_REV_A = EVAL_DIR / "human_audit_reviewer_A.csv"
DEFAULT_REV_B = EVAL_DIR / "human_audit_reviewer_B.csv"
DEFAULT_KEY = EVAL_DIR / "audit_key.json"
DEFAULT_ADJ = EVAL_DIR / "human_audit_adjudicator.csv"
DEFAULT_OUT = EVAL_DIR / "results" / "final_adjudicated_metrics.json"

VALID_CORRECTNESS = {"correct", "wrong_citation", "misattribution", "fabrication"}
VALID_HINGLISH = {"yes", "no"}

ADJ_COLUMNS = [
    "sample_id",
    "source_clause",
    "explanation",
    "cited_id",
    "quote",
    "hinglish_output",
    "reviewer_A_label",
    "reviewer_B_label",
    "adjudicated_label",
    "reviewer_A_hinglish",
    "reviewer_B_hinglish",
    "adjudicated_hinglish",
]


def _load_csv(path: pathlib.Path) -> Dict[str, Dict[str, str]]:
    out: Dict[str, Dict[str, str]] = {}
    with path.open("r", newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            sid = (row.get("sample_id") or "").strip()
            if sid:
                out[sid] = row
    return out


def export_disagreements(rev_a_path: pathlib.Path, rev_b_path: pathlib.Path, out_adj_path: pathlib.Path) -> None:
    rev_a = _load_csv(rev_a_path)
    rev_b = _load_csv(rev_b_path)
    disagreements: List[List[str]] = []

    for sid, row_a in rev_a.items():
        row_b = rev_b.get(sid, {})
        la = (row_a.get("label_correctness") or "").strip().lower()
        lb = (row_b.get("label_correctness") or "").strip().lower()
        ha = (row_a.get("hinglish_accurate") or "").strip().lower()
        hb = (row_b.get("hinglish_accurate") or "").strip().lower()

        label_diff = bool(la and lb and la != lb)
        hing_diff = bool(ha and hb and ha != hb)
        if not (label_diff or hing_diff):
            continue

        disagreements.append(
            [
                sid,
                row_a.get("source_clause", ""),
                row_a.get("explanation", ""),
                row_a.get("cited_id", ""),
                row_a.get("quote", ""),
                row_a.get("hinglish_output", ""),
                la,
                lb,
                "" if label_diff else la,
                ha,
                hb,
                "" if hing_diff else ha,
            ]
        )

    with out_adj_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(ADJ_COLUMNS)
        writer.writerows(disagreements)

    print(f"Exported {len(disagreements)} disagreement rows to {out_adj_path}")


def finalize_metrics(
    rev_a_path: pathlib.Path,
    rev_b_path: pathlib.Path,
    adj_path: pathlib.Path,
    key_path: pathlib.Path,
    out_path: pathlib.Path,
) -> None:
    rev_a = _load_csv(rev_a_path)
    rev_b = _load_csv(rev_b_path)
    adj = _load_csv(adj_path) if adj_path.exists() else {}
    key_map = json.loads(key_path.read_text(encoding="utf-8"))

    by_cfg_labels: Dict[str, List[str]] = defaultdict(list)
    by_cfg_hing: Dict[str, List[str]] = defaultdict(list)
    unresolved = 0

    for sid, meta in key_map.items():
        cfg = meta["config"]
        la = (rev_a.get(sid, {}).get("label_correctness") or "").strip().lower()
        lb = (rev_b.get(sid, {}).get("label_correctness") or "").strip().lower()
        adj_row = adj.get(sid, {})
        l_adj = (adj_row.get("adjudicated_label") or "").strip().lower()

        final_label = l_adj if l_adj in VALID_CORRECTNESS else (la if la == lb and la in VALID_CORRECTNESS else "")
        if final_label:
            by_cfg_labels[cfg].append(final_label)
        elif la in VALID_CORRECTNESS or lb in VALID_CORRECTNESS:
            unresolved += 1

        ha = (rev_a.get(sid, {}).get("hinglish_accurate") or "").strip().lower()
        hb = (rev_b.get(sid, {}).get("hinglish_accurate") or "").strip().lower()
        h_adj = (adj_row.get("adjudicated_hinglish") or "").strip().lower()

        final_hing = h_adj if h_adj in VALID_HINGLISH else (ha if ha == hb and ha in VALID_HINGLISH else "")
        if final_hing:
            by_cfg_hing[cfg].append(final_hing)

    per_config = []
    for cfg in sorted(set(by_cfg_labels.keys()) | set(by_cfg_hing.keys())):
        labels = by_cfg_labels.get(cfg, [])
        n = len(labels)
        hallucinations = sum(1 for x in labels if x in {"wrong_citation", "misattribution", "fabrication"})
        wrong_cites = sum(1 for x in labels if x == "wrong_citation")
        strict_correct = sum(1 for x in labels if x == "correct")

        hings = by_cfg_hing.get(cfg, [])
        hing_yes = sum(1 for x in hings if x == "yes")

        per_config.append(
            {
                "config": cfg,
                "adjudicated_count": n,
                "hallucination_rate_pct": round((hallucinations / n) * 100, 2) if n else 0.0,
                "citation_accuracy_pct": round(((n - wrong_cites) / n) * 100, 2) if n else 0.0,
                "strict_correct_pct": round((strict_correct / n) * 100, 2) if n else 0.0,
                "hinglish_accuracy_pct": round((hing_yes / len(hings)) * 100, 2) if hings else 0.0,
            }
        )

    result = {"unresolved_disagreements": unresolved, "per_config": per_config}
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(description="Export and resolve Reviewer A/B disagreements.")
    parser.add_argument("--export-disagreements", action="store_true")
    parser.add_argument("--finalize", action="store_true")
    parser.add_argument("--reviewer-a", type=pathlib.Path, default=DEFAULT_REV_A)
    parser.add_argument("--reviewer-b", type=pathlib.Path, default=DEFAULT_REV_B)
    parser.add_argument("--adjudicator", type=pathlib.Path, default=DEFAULT_ADJ)
    parser.add_argument("--key", type=pathlib.Path, default=DEFAULT_KEY)
    parser.add_argument("--output", type=pathlib.Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    if args.export_disagreements:
        export_disagreements(args.reviewer_a, args.reviewer_b, args.adjudicator)
    if args.finalize:
        finalize_metrics(args.reviewer_a, args.reviewer_b, args.adjudicator, args.key, args.output)
    if not args.export_disagreements and not args.finalize:
        parser.print_help()


if __name__ == "__main__":
    main()

