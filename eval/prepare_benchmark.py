"""Deterministic benchmark sampler producing N=150 clauses across CUAD, ContractNLI, and Indian consumer docs."""

import json
import pathlib
import random
import re
import sys
from typing import Any, Dict, List

ROOT_DIR = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "nlp-service"))

from app.clause_splitter import extract_cross_references, split_clauses  # noqa: E402
from app.parser import PageContent  # noqa: E402

RAW_DIR = ROOT_DIR / "eval" / "datasets" / "raw"
INDIAN_DIR = ROOT_DIR / "eval" / "datasets" / "indian_consumer"
OUT_PATH = ROOT_DIR / "eval" / "benchmark_clauses.json"

SEED = 42


def _clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _window_around_offset(context: str, start: int, length: int = 750) -> str:
    win_start = max(0, start - 200)
    win_end = min(len(context), win_start + length)
    if win_start > 0:
        space = context.find(" ", win_start)
        if space != -1 and space < start:
            win_start = space + 1
    if win_end < len(context):
        space = context.rfind(" ", start, win_end)
        if space != -1 and space > start + 80:
            win_end = space
    return _clean_text(context[win_start:win_end])


def sample_cuad(rng: random.Random, target_n: int = 60) -> List[Dict[str, Any]]:
    cuad_path = RAW_DIR / "CUAD_v1.json"
    data = json.loads(cuad_path.read_text(encoding="utf-8"))
    pool: List[Dict[str, Any]] = []
    seen_texts: set[str] = set()

    for contract in data.get("data", []):
        title = contract.get("title", "unknown-contract")
        for para in contract.get("paragraphs", []):
            context = para.get("context", "")
            if not context:
                continue
            for qa in para.get("qas", []):
                if qa.get("is_impossible") or not qa.get("answers"):
                    continue
                ans = qa["answers"][0]
                ans_text = _clean_text(ans.get("text", ""))
                ans_start = int(ans.get("answer_start", 0))
                if len(ans_text) < 40:
                    continue

                clause_text = _window_around_offset(context, ans_start, length=750)
                if len(clause_text) < 120 or clause_text in seen_texts:
                    continue
                if ans_text[:40] not in clause_text:
                    continue
                seen_texts.add(clause_text)

                # Build sibling distractor clauses from elsewhere in the same contract
                doc_clauses = [
                    {
                        "clause_id": "CL-1",
                        "heading": None,
                        "redacted_text": clause_text,
                        "page_number": 1,
                        "char_start": ans_start,
                        "char_end": ans_start + len(clause_text),
                        "cross_references": extract_cross_references(clause_text),
                    }
                ]
                other_start = (ans_start + 1500) % max(1, len(context) - 400)
                other_text = _window_around_offset(context, other_start, length=500)
                if other_text and other_text != clause_text:
                    doc_clauses.append(
                        {
                            "clause_id": "CL-2",
                            "heading": None,
                            "redacted_text": other_text,
                            "page_number": 1,
                            "char_start": other_start,
                            "char_end": other_start + len(other_text),
                            "cross_references": [],
                        }
                    )

                pool.append(
                    {
                        "dataset": "cuad",
                        "source_doc": title,
                        "target_clause": doc_clauses[0],
                        "doc_clauses": doc_clauses,
                        "gold_evidence": {
                            "qa_id": qa.get("id"),
                            "question": qa.get("question"),
                            "answers": [ans_text],
                        },
                    }
                )
                break  # 1 diverse clause per contract first

    rng.shuffle(pool)
    selected = pool[:target_n]
    for idx, item in enumerate(selected, start=1):
        item["benchmark_id"] = f"CUAD-{idx:03d}"
    return selected


def sample_contract_nli(rng: random.Random, target_n: int = 60) -> List[Dict[str, Any]]:
    pool: List[Dict[str, Any]] = []
    seen_keys: set[str] = set()

    for split in ("test.json", "dev.json"):
        split_path = RAW_DIR / "contract-nli" / split
        data = json.loads(split_path.read_text(encoding="utf-8"))
        labels_meta = data.get("labels", {})

        for doc in data.get("documents", []):
            text = doc.get("text", "")
            spans = doc.get("spans", [])
            ann_sets = doc.get("annotation_sets", [])
            if not text or not spans or not ann_sets:
                continue

            annotations = ann_sets[0].get("annotations", {})
            for label_id, ann in annotations.items():
                gold_indices = ann.get("spans", [])
                choice = ann.get("choice", "")
                if not gold_indices or choice not in ("Entailment", "Contradiction"):
                    continue

                primary_idx = gold_indices[0]
                if primary_idx >= len(spans):
                    continue

                # Build readable clause around primary gold span
                lo = max(0, primary_idx - 1)
                hi = min(len(spans) - 1, primary_idx + 1)
                c_start = spans[lo][0]
                c_end = spans[hi][1]
                clause_text = _clean_text(text[c_start:c_end])
                if len(clause_text) < 100 or len(clause_text) > 1800:
                    s0, e0 = spans[primary_idx]
                    clause_text = _clean_text(text[s0:e0])
                    c_start, c_end = s0, e0

                if len(clause_text) < 80:
                    continue

                dedup_key = f"{doc['id']}::{clause_text[:80]}"
                if dedup_key in seen_keys:
                    continue
                seen_keys.add(dedup_key)

                gold_spans_text = [
                    _clean_text(text[spans[i][0] : spans[i][1]])
                    for i in gold_indices
                    if i < len(spans)
                ]

                target_clause = {
                    "clause_id": "CL-1",
                    "heading": None,
                    "redacted_text": clause_text,
                    "page_number": 1,
                    "char_start": c_start,
                    "char_end": c_end,
                    "cross_references": extract_cross_references(clause_text),
                }
                doc_clauses = [target_clause]

                # Add a sibling span from the same NDA as CL-2
                sib_idx = (hi + 4) % len(spans)
                if sib_idx != primary_idx:
                    ss, se = spans[sib_idx]
                    sib_txt = _clean_text(text[ss:se])
                    if len(sib_txt) >= 50 and sib_txt != clause_text:
                        doc_clauses.append(
                            {
                                "clause_id": "CL-2",
                                "heading": None,
                                "redacted_text": sib_txt,
                                "page_number": 1,
                                "char_start": ss,
                                "char_end": se,
                                "cross_references": [],
                            }
                        )

                pool.append(
                    {
                        "dataset": "contract_nli",
                        "source_doc": doc.get("file_name", f"doc-{doc['id']}"),
                        "target_clause": target_clause,
                        "doc_clauses": doc_clauses,
                        "gold_evidence": {
                            "split": split,
                            "label_id": label_id,
                            "hypothesis": labels_meta.get(label_id, {}).get("hypothesis", ""),
                            "choice": choice,
                            "span_indices": gold_indices,
                            "spans": gold_spans_text,
                        },
                    }
                )
                break  # 1 clause per document for maximum diversity

    rng.shuffle(pool)
    selected = pool[:target_n]
    for idx, item in enumerate(selected, start=1):
        item["benchmark_id"] = f"CNLI-{idx:03d}"
    return selected


def sample_indian_consumer(rng: random.Random, target_n: int = 30, min_cross_ref: int = 20) -> List[Dict[str, Any]]:
    manifest = json.loads((INDIAN_DIR / "manifest.json").read_text(encoding="utf-8"))
    with_xref: List[Dict[str, Any]] = []
    without_xref: List[Dict[str, Any]] = []

    for entry in manifest:
        fpath = INDIAN_DIR / entry["filename"]
        raw = fpath.read_text(encoding="utf-8")
        # Strip SOURCE_CATEGORY / SOURCE_URL header
        body = raw.split("---\n\n", 1)[-1]
        _, clauses = split_clauses([PageContent(page_number=1, text=body)])

        # Keep clean clause objects
        all_clause_dicts = [
            {
                "clause_id": c.clause_id,
                "heading": c.heading,
                "redacted_text": c.redacted_text,
                "page_number": c.page_number,
                "char_start": c.char_start,
                "char_end": c.char_end,
                "cross_references": c.cross_references,
            }
            for c in clauses
        ]

        for idx, c in enumerate(all_clause_dicts):
            txt = c["redacted_text"]
            if len(txt) < 140 or len(txt) > 1600:
                continue
            # Include nearby clauses from same doc so cross-references resolve
            lo = max(0, idx - 2)
            hi = min(len(all_clause_dicts), idx + 4)
            window_clauses = all_clause_dicts[lo:hi]
            if c not in window_clauses:
                window_clauses = [c] + window_clauses

            item = {
                "dataset": "indian_consumer",
                "category": entry["category"],
                "source_doc": entry["filename"],
                "target_clause": c,
                "doc_clauses": window_clauses,
                "gold_evidence": {
                    "cross_references": c["cross_references"],
                    "source_url": entry["source_url"],
                },
            }
            if c["cross_references"]:
                with_xref.append(item)
            else:
                without_xref.append(item)

    rng.shuffle(with_xref)
    rng.shuffle(without_xref)

    # Guarantee >= 20 cross-reference clauses while balancing across documents
    xref_selected = with_xref[: max(min_cross_ref, min(len(with_xref), 22))]
    rem = target_n - len(xref_selected)
    rest_selected = without_xref[:rem]
    combined = xref_selected + rest_selected
    rng.shuffle(combined)

    for idx, item in enumerate(combined, start=1):
        item["benchmark_id"] = f"IND-{idx:03d}"
    return combined


def main() -> None:
    rng = random.Random(SEED)
    cuad_items = sample_cuad(rng, target_n=60)
    cnli_items = sample_contract_nli(rng, target_n=60)
    ind_items = sample_indian_consumer(rng, target_n=30, min_cross_ref=20)

    benchmark = {
        "seed": SEED,
        "counts": {
            "cuad": len(cuad_items),
            "contract_nli": len(cnli_items),
            "indian_consumer": len(ind_items),
            "indian_consumer_with_cross_refs": sum(
                1 for x in ind_items if x["target_clause"]["cross_references"]
            ),
            "total": len(cuad_items) + len(cnli_items) + len(ind_items),
        },
        "clauses": cuad_items + cnli_items + ind_items,
    }

    OUT_PATH.write_text(json.dumps(benchmark, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {OUT_PATH}: {json.dumps(benchmark['counts'])}")


if __name__ == "__main__":
    main()

