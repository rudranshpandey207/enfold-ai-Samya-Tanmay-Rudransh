"""B-cubed precision, recall, and F1 scorer for Module 2.

STRICT ISOLATION: This is the ONLY file in engine/ allowed to read the answer key.
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

DEFAULT_KEY_PATH = Path("world/answer_key.json")
FALLBACK_KEY_PATH = Path(__file__).resolve().parent / "mock_answer_key.json"


def compute_bcubed(clusters_data: dict[str, Any], key_data: dict[str, Any]) -> dict[str, Any]:
    """Compute per-item B-cubed precision, recall, and F1.

    Decoys with campaign_id=None are treated as singleton truth classes.
    Unclustered indicators are treated as singleton predicted clusters.
    """
    truth_indicators: dict[str, dict[str, Any]] = key_data["indicators"]
    all_ids = sorted(truth_indicators.keys())

    # Map each indicator to its predicted cluster set
    pred_cluster_of: dict[str, set[str]] = {}
    for c in clusters_data.get("clusters", []):
        members = set(c.get("indicator_ids", []))
        for iid in members:
            pred_cluster_of[iid] = members

    # Map each campaign_id to its true class set
    camp_sets: dict[str, set[str]] = defaultdict(set)
    for iid, info in truth_indicators.items():
        cid = info.get("campaign_id")
        if cid:
            camp_sets[cid].add(iid)

    prec_sum = 0.0
    rec_sum = 0.0
    for iid in all_ids:
        pred_set = pred_cluster_of.get(iid, {iid})
        cid = truth_indicators[iid].get("campaign_id")
        true_set = camp_sets[cid] if cid else {iid}
        overlap = len(pred_set & true_set)
        prec_sum += overlap / len(pred_set)
        rec_sum += overlap / len(true_set)

    n = len(all_ids)
    precision = round(prec_sum / n, 4) if n else 0.0
    recall = round(rec_sum / n, 4) if n else 0.0
    f1 = round(2 * precision * recall / (precision + recall), 4) if (precision + recall) > 0 else 0.0

    return {
        "n_items": n,
        "n_clusters": len(clusters_data.get("clusters", [])),
        "bcubed_precision": precision,
        "bcubed_recall": recall,
        "bcubed_f1": f1,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="B-cubed evaluator for Module 2 clusters.")
    ap.add_argument("--clusters", type=Path, default=Path("engine/output/clusters.json"))
    ap.add_argument("--key", type=Path, default=DEFAULT_KEY_PATH)
    ap.add_argument("--out", type=Path, default=Path("engine/output/score.json"))
    args = ap.parse_args(argv)

    key_path = args.key if args.key.exists() else FALLBACK_KEY_PATH
    print(f"[eval_bcubed] using answer key: {key_path}")

    clusters_data = json.loads(args.clusters.read_text(encoding="utf-8"))
    key_data = json.loads(key_path.read_text(encoding="utf-8"))
    score = compute_bcubed(clusters_data, key_data)
    score["key_used"] = str(key_path)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(score, indent=2) + "\n", encoding="utf-8")

    print("\n+----------------------+----------+")
    print("| Metric               | Value    |")
    print("+----------------------+----------+")
    print(f"| Items                | {score['n_items']:<8} |")
    print(f"| Predicted Clusters   | {score['n_clusters']:<8} |")
    print(f"| B-cubed Precision    | {score['bcubed_precision']:<8.4f} |")
    print(f"| B-cubed Recall       | {score['bcubed_recall']:<8.4f} |")
    print(f"| B-cubed F1           | {score['bcubed_f1']:<8.4f} |")
    print("+----------------------+----------+\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
