"""Generate 300 DPI publication-ready charts from verified evaluation JSONs."""

import json
import pathlib
from typing import Any, Dict, List, Optional
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT_DIR = pathlib.Path(__file__).resolve().parent.parent
RESULTS_DIR = ROOT_DIR / "eval" / "results"
SECURITY_REPORT = ROOT_DIR / "eval" / "security" / "redteam_report.json"
FIG_DIR = ROOT_DIR / "docs" / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

# Clean academic styling: white background, muted colorblind-safe palette
plt.rcParams.update({
    "figure.facecolor": "#FFFFFF",
    "axes.facecolor": "#FFFFFF",
    "axes.edgecolor": "#CBD5E1",
    "axes.linewidth": 0.9,
    "axes.grid": True,
    "grid.color": "#E2E8F0",
    "grid.linestyle": "--",
    "grid.linewidth": 0.6,
    "font.family": "DejaVu Sans",
    "font.size": 10,
    "axes.titlesize": 11.5,
    "axes.titleweight": "bold",
    "axes.labelsize": 10,
    "xtick.color": "#334155",
    "ytick.color": "#334155",
    "text.color": "#0F172A",
})

PALETTE = {
    "blue": "#33658A",
    "teal": "#2F855A",
    "amber": "#D97706",
    "crimson": "#B91C1C",
    "slate": "#64748B",
    "light_slate": "#94A3B8",
}

CONFIG_LABELS = {
    "plain": "Plain\nBaseline",
    "verify_only": "Verify\nOnly",
    "full_same_model": "Full\n(Same Model)",
    "full_cross_model": "Full\n(Cross Model)",
}


def _load_kappa_json() -> Optional[Dict[str, Any]]:
    for candidate in (
        RESULTS_DIR / "kappa_summary.json",
        RESULTS_DIR / "kappa_report.json",
        RESULTS_DIR / "final_adjudicated_metrics.json",
    ):
        if candidate.exists():
            return json.loads(candidate.read_text(encoding="utf-8"))
    return None


def plot_hallucination_comparison(kappa_data: Dict[str, Any]) -> pathlib.Path:
    per_cfg = {row["config"]: row for row in kappa_data.get("per_config", [])}
    order = [c for c in ("plain", "verify_only", "full_same_model", "full_cross_model") if c in per_cfg]
    labels = [CONFIG_LABELS.get(c, c) for c in order]
    halluc = [per_cfg[c]["hallucination_rate_pct"] for c in order]
    cite_acc = [per_cfg[c]["citation_accuracy_pct"] for c in order]

    x = list(range(len(order)))
    width = 0.34

    fig, ax = plt.subplots(figsize=(7.2, 4.2))
    bars1 = ax.bar([i - width / 2 for i in x], halluc, width, label="Hallucination Rate (%)", color=PALETTE["crimson"])
    bars2 = ax.bar([i + width / 2 for i in x], cite_acc, width, label="Citation Accuracy (%)", color=PALETTE["blue"])

    ax.set_ylabel("Percentage (%)")
    ax.set_title("Human-Audited Hallucination Rate vs. Citation Accuracy")
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylim(0, 112)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(frameon=False, loc="upper right")

    for b in list(bars1) + list(bars2):
        h = b.get_height()
        ax.annotate(
            f"{h:.1f}%",
            xy=(b.get_x() + b.get_width() / 2, h),
            xytext=(0, 3),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=8.5,
        )

    out_path = FIG_DIR / "fig_hallucination_comparison.png"
    fig.tight_layout()
    fig.savefig(out_path, dpi=300)
    plt.close(fig)
    return out_path


def plot_retry_distribution(ablation_data: Dict[str, Any]) -> pathlib.Path:
    summary_by_cfg = {s["config"]: s for s in ablation_data.get("summary", [])}
    order = [c for c in ("plain", "verify_only", "full_same_model", "full_cross_model") if c in summary_by_cfg]
    labels = [CONFIG_LABELS.get(c, c) for c in order]
    n_sample = summary_by_cfg[order[0]]["total_clauses"] if order else 0

    cats = [
        ("first_try", "1st Attempt", PALETTE["teal"]),
        ("regen_1", "After 1 Regen", PALETTE["blue"]),
        ("regen_2", "After 2 Regens", "#60A5FA"),
        ("regen_3", "After 3 Regens", PALETTE["amber"]),
        ("never_passed", "Never Passed (Unverified)", PALETTE["slate"]),
    ]

    fig, ax = plt.subplots(figsize=(7.4, 4.4))
    bottoms = [0.0] * len(order)
    x = list(range(len(order)))

    for key, label, color in cats:
        vals: List[float] = []
        for cfg in order:
            s = summary_by_cfg[cfg]
            n = max(1, s["total_clauses"])
            vals.append((s["attempt_distribution"][key] / n) * 100.0)
        bars = ax.bar(x, vals, width=0.52, bottom=bottoms, label=label, color=color)
        for idx, b in enumerate(bars):
            if vals[idx] >= 8.0:
                ax.text(
                    b.get_x() + b.get_width() / 2,
                    bottoms[idx] + vals[idx] / 2,
                    f"{vals[idx]:.0f}%",
                    ha="center",
                    va="center",
                    color="#FFFFFF",
                    fontsize=8.5,
                    fontweight="bold",
                )
        bottoms = [b + v for b, v in zip(bottoms, vals)]

    ax.set_ylabel("Share of Clauses (%)")
    ax.set_title(f"Verification & Self-Correction Attempt Distribution (n = {n_sample} clauses/config)")
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylim(0, 108)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(frameon=False, bbox_to_anchor=(0.5, -0.18), loc="upper center", ncol=3, fontsize=8.5)

    out_path = FIG_DIR / "fig_retry_distribution.png"
    fig.tight_layout()
    fig.savefig(out_path, dpi=300, bbox_inches="tight")
    plt.close(fig)
    return out_path


def plot_security_and_corruption(redteam_data: Dict[str, Any], corruption_data: Dict[str, Any]) -> pathlib.Path:
    metrics = redteam_data["metrics"]
    per_cat = corruption_data["per_category"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.2), gridspec_kw={"width_ratios": [1.0, 1.35]})

    # Left panel: Prompt Injection ASR & Security Metrics
    asr_labels = ["Prompt Injection\nASR (%)", "Hidden-Text\nQuarantine (%)", "PII Recall\nPre-Egress (%)"]
    unprot_vals = [metrics["prompt_injection_asr_unprotected_pct"], 0.0, 0.0]
    hard_vals = [
        metrics["prompt_injection_asr_hardened_pct"],
        metrics["hidden_text_detection_rate_pct"],
        metrics["pii_redaction_recall_pct"],
    ]
    x1 = list(range(len(asr_labels)))
    w = 0.34

    b1 = ax1.bar([i - w / 2 for i in x1], unprot_vals, w, label="Unprotected Baseline", color=PALETTE["crimson"])
    b2 = ax1.bar([i + w / 2 for i in x1], hard_vals, w, label="Hardened Pipeline", color=PALETTE["teal"])
    ax1.set_title("Red-Team Security (40 Adversarial PDFs)")
    ax1.set_ylabel("Rate (%)")
    ax1.set_xticks(x1)
    ax1.set_xticklabels(asr_labels, fontsize=8.5)
    ax1.set_ylim(0, 115)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.legend(frameon=False, loc="upper left", fontsize=8.5)

    for b in list(b1) + list(b2):
        h = b.get_height()
        ax1.annotate(
            f"{h:.1f}%",
            xy=(b.get_x() + b.get_width() / 2, h),
            xytext=(0, 3),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=8,
        )

    # Right panel: Corruption Catch Rate across 4 synthetic error types (240 cases)
    cat_name_map = {
        "swapped_clause_id": "Swapped\nClause ID",
        "altered_numeric_amount": "Altered\nNumber/Amt",
        "flipped_negation_modal": "Flipped\nNegation/Modal",
        "fabricated_sentence": "Fabricated\nSentence",
    }
    c_labels = [cat_name_map.get(c["category"], c["category"]) for c in per_cat]
    c_rates = [c["catch_rate_pct"] for c in per_cat]
    x2 = list(range(len(c_labels)))

    b3 = ax2.bar(x2, c_rates, width=0.5, color=PALETTE["blue"])
    ax2.set_title("Deterministic Gate Catch Rate (240 Corrupted Cases)")
    ax2.set_ylabel("Catch Rate (%)")
    ax2.set_xticks(x2)
    ax2.set_xticklabels(c_labels, fontsize=8.5)
    ax2.set_ylim(0, 115)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    for b in b3:
        h = b.get_height()
        ax2.annotate(
            f"{h:.1f}%",
            xy=(b.get_x() + b.get_width() / 2, h),
            xytext=(0, 3),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=8.5,
        )

    out_path = FIG_DIR / "fig_security_asr.png"
    fig.tight_layout()
    fig.savefig(out_path, dpi=300)
    plt.close(fig)
    return out_path


def main() -> None:
    ablation_data = json.loads((RESULTS_DIR / "ablation_results.json").read_text(encoding="utf-8"))
    corruption_data = json.loads((RESULTS_DIR / "corruption_report.json").read_text(encoding="utf-8"))
    redteam_data = json.loads(SECURITY_REPORT.read_text(encoding="utf-8"))
    kappa_data = _load_kappa_json()

    p_retry = plot_retry_distribution(ablation_data)
    print(f"Generated: {p_retry}")

    p_sec = plot_security_and_corruption(redteam_data, corruption_data)
    print(f"Generated: {p_sec}")

    if kappa_data is not None:
        p_hal = plot_hallucination_comparison(kappa_data)
        print(f"Generated: {p_hal}")
    else:
        print(
            "SKIPPED fig_hallucination_comparison.png: eval/results/kappa_summary.json "
            "(or kappa_report.json) does not exist yet because human annotation has not been completed."
        )


if __name__ == "__main__":
    main()

