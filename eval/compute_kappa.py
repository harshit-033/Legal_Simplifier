"""Computes Hallucination Rate, Citation Accuracy, Hinglish Accuracy, and inter-annotator Cohen's kappa."""

import argparse
import csv
import json
import pathlib
from collections import defaultdict
from typing import Dict, List, Tuple

EVAL_DIR = pathlib.Path(__file__).resolve().parent
DEFAULT_REV_A = EVAL_DIR / "human_audit_reviewer_A.csv"
DEFAULT_REV_B = EVAL_DIR / "human_audit_reviewer_B.csv"
DEFAULT_KEY = EVAL_DIR / "audit_key.json"
OUT_REPORT = EVAL_DIR / "results" / "kappa_report.json"

VALID_CORRECTNESS = {"correct", "wrong_citation", "misattribution", "fabrication"}
VALID_HINGLISH = {"yes", "no"}


def cohens_kappa(labels_a: List[str], labels_b: List[str]) -> float:
    n = len(labels_a)
    if n == 0:
        return 0.0
    categories = sorted(set(labels_a) | set(labels_b))
    agree = sum(1 for a, b in zip(labels_a, labels_b) if a == b)
    p_o = agree / n

    p_e = 0.0
    for cat in categories:
        count_a = sum(1 for a in labels_a if a == cat)
        count_b = sum(1 for b in labels_b if b == cat)
        p_e += (count_a / n) * (count_b / n)

    if abs(1.0 - p_e) < 1e-12:
        return 1.0 if abs(p_o - 1.0) < 1e-12 else 0.0
    return (p_o - p_e) / (1.0 - p_e)


def _read_csv_map(path: pathlib.Path) -> Dict[str, Dict[str, str]]:
    rows: Dict[str, Dict[str, str]] = {}
    with path.open("r", newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            sid = (row.get("sample_id") or "").strip()
            if sid:
                rows[sid] = {
                    "label_correctness": (row.get("label_correctness") or "").strip().lower(),
                    "hinglish_accurate": (row.get("hinglish_accurate") or "").strip().lower(),
                }
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description="Compute human audit metrics and Cohen's kappa.")
    parser.add_argument("--reviewer-a", type=pathlib.Path, default=DEFAULT_REV_A)
    parser.add_argument("--reviewer-b", type=pathlib.Path, default=DEFAULT_REV_B)
    parser.add_argument("--key", type=pathlib.Path, default=DEFAULT_KEY)
    parser.add_argument("--output", type=pathlib.Path, default=OUT_REPORT)
    args = parser.parse_args()

    rev_a = _read_csv_map(args.reviewer_a)
    rev_b = _read_csv_map(args.reviewer_b)
    key_map = json.loads(args.key.read_text(encoding="utf-8"))

    paired_correctness: List[Tuple[str, str, str]] = []
    paired_hinglish: List[Tuple[str, str, str]] = []

    for sid, meta in key_map.items():
        cfg = meta["config"]
        a_row = rev_a.get(sid, {})
        b_row = rev_b.get(sid, {})

        la = a_row.get("label_correctness", "")
        lb = b_row.get("label_correctness", "")
        if la in VALID_CORRECTNESS and lb in VALID_CORRECTNESS:
            paired_correctness.append((cfg, la, lb))

        ha = a_row.get("hinglish_accurate", "")
        hb = b_row.get("hinglish_accurate", "")
        if ha in VALID_HINGLISH and hb in VALID_HINGLISH:
            paired_hinglish.append((cfg, ha, hb))

    overall_kappa_correctness = cohens_kappa(
        [x[1] for x in paired_correctness],
        [x[2] for x in paired_correctness],
    )
    overall_kappa_hinglish = cohens_kappa(
        [x[1] for x in paired_hinglish],
        [x[2] for x in paired_hinglish],
    )

    by_cfg_corr: Dict[str, List[Tuple[str, str]]] = defaultdict(list)
    for cfg, la, lb in paired_correctness:
        by_cfg_corr[cfg].append((la, lb))

    by_cfg_hing: Dict[str, List[Tuple[str, str]]] = defaultdict(list)
    for cfg, ha, hb in paired_hinglish:
        by_cfg_hing[cfg].append((ha, hb))

    per_config: List[Dict[str, object]] = []
    for cfg in sorted(set(by_cfg_corr.keys()) | set(by_cfg_hing.keys())):
        corr_pairs = by_cfg_corr.get(cfg, [])
        all_labels = [lbl for pair in corr_pairs for lbl in pair]
        n_labels = len(all_labels)

        hallucinations = sum(
            1 for lbl in all_labels if lbl in {"wrong_citation", "misattribution", "fabrication"}
        )
        wrong_cites = sum(1 for lbl in all_labels if lbl == "wrong_citation")
        strict_correct = sum(1 for lbl in all_labels if lbl == "correct")

        hing_pairs = by_cfg_hing.get(cfg, [])
        all_hing = [h for pair in hing_pairs for h in pair]
        hing_yes = sum(1 for h in all_hing if h == "yes")

        per_config.append(
            {
                "config": cfg,
                "annotated_pairs": len(corr_pairs),
                "hallucination_rate_pct": round((hallucinations / n_labels) * 100, 2) if n_labels else 0.0,
                "citation_accuracy_pct": round(((n_labels - wrong_cites) / n_labels) * 100, 2)
                if n_labels
                else 0.0,
                "strict_correct_pct": round((strict_correct / n_labels) * 100, 2) if n_labels else 0.0,
                "hinglish_accuracy_pct": round((hing_yes / len(all_hing)) * 100, 2) if all_hing else 0.0,
                "kappa_correctness": round(
                    cohens_kappa([p[0] for p in corr_pairs], [p[1] for p in corr_pairs]), 4
                ),
                "kappa_hinglish": round(
                    cohens_kappa([p[0] for p in hing_pairs], [p[1] for p in hing_pairs]), 4
                ),
            }
        )

    report = {
        "overall_paired_correctness_count": len(paired_correctness),
        "overall_paired_hinglish_count": len(paired_hinglish),
        "overall_kappa_correctness": round(overall_kappa_correctness, 4),
        "overall_kappa_hinglish": round(overall_kappa_hinglish, 4),
        "per_config": per_config,
    }

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()

