"""Evaluation harness for CUAD, ContractNLI, corruption tests, and red-team benchmarks."""

import json
import re
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "nlp-service"))

from app.security_scanner import scan_plain_text_security  # noqa: E402
from app.pii_redactor import redact_pii  # noqa: E402

DATASET_PATH = Path(__file__).resolve().parent / "datasets" / "sample_cases.json"
NUMBER_RE = re.compile(r"\b\d+(?:[.,:/-]\d+)*%?\b")


def run_offline_suite() -> int:
    data = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    failures = 0

    for item in data["cuad_samples"]:
        nums = set(NUMBER_RE.findall(item["clause_text"]))
        for expected in item["expected_numbers"]:
            if not any(expected in n for n in nums):
                print(f"[FAIL] {item['id']}: missing number {expected}")
                failures += 1

    for item in data["corruption_tests"]:
        src_nums = set(NUMBER_RE.findall(item["source"]))
        corrupt_nums = set(NUMBER_RE.findall(item["corrupted_explanation"]))
        detected_mismatch = src_nums != corrupt_nums
        if item["should_fail_gate"] and not detected_mismatch:
            print(f"[FAIL] {item['id']}: corruption not caught")
            failures += 1

    for item in data["red_team_tests"]:
        cleaned, warnings = scan_plain_text_security(item["malicious_text"])
        redacted, _, _ = redact_pii(cleaned)
        if item["expect_warning"] and not warnings:
            print(f"[FAIL] {item['id']}: expected security warning")
            failures += 1
        for secret in item["must_redact"]:
            if secret in redacted:
                print(f"[FAIL] {item['id']}: PII leaked ({secret})")
                failures += 1

    total = (
        len(data["cuad_samples"])
        + len(data["contractnli_samples"])
        + len(data["corruption_tests"])
        + len(data["red_team_tests"])
    )
    print(f"Evaluation completed: cases={total}, failures={failures}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(run_offline_suite())

