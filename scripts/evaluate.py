#!/usr/bin/env python3
"""
Evaluation script - the ONLY runtime code allowed to read world/answer_key.json.

Scores a Module 2 output file (contract: docs/INTEGRATION.md) against the hidden ground truth.

Usage:
    python scripts/evaluate.py output/clusters.json
    python scripts/evaluate.py output/clusters.json --world world/sample --report output/eval_report.json
    python scripts/evaluate.py output/clusters.json --min-score 0.7      # non-zero exit if below (for CI)

Standard library only.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BENIGN = "__benign__"


class ContractError(ValueError):
    pass


def load_json(p: Path):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ContractError(f"file not found: {p}")
    except json.JSONDecodeError as e:
        raise ContractError(f"{p} is not valid JSON: {e}")


def check_contract(pred: dict, valid_ids: set[str]) -> dict[str, str]:
    """Validate clusters.json and return indicator_id -> cluster_id."""
    if not isinstance(pred, dict) or not isinstance(pred.get("clusters"), list):
        raise ContractError("clusters.json must be an object with a 'clusters' list")
    assign: dict[str, str] = {}
    seen_cids = set()
    for n, c in enumerate(pred["clusters"]):
        cid = c.get("cluster_id")
        ids = c.get("indicator_ids")
        if not isinstance(cid, str) or not isinstance(ids, list):
            raise ContractError(f"cluster #{n} needs string 'cluster_id' and list 'indicator_ids'")
        if cid in seen_cids:
            raise ContractError(f"duplicate cluster_id {cid}")
        seen_cids.add(cid)
        for i in ids:
            if i not in valid_ids:
                raise ContractError(f"cluster {cid}: unknown indicator id {i}")
            if i in assign:
                raise ContractError(f"indicator {i} is in two clusters ({assign[i]}, {cid})")
            assign[i] = cid
    return assign


def evaluate(pred: dict, key: dict) -> dict:
    truth = key["indicators"]
    valid = set(truth)
    assign = check_contract(pred, valid)
    label = {i: (e["campaign_id"] or BENIGN) for i, e in truth.items()}

    members: dict[str, list[str]] = defaultdict(list)
    for i, c in assign.items():
        members[c].append(i)

    # A cluster "asserts" a campaign if it holds >=2 indicators of one campaign; it is then attributed to the
    # most common campaign inside it. Otherwise it is treated as a benign/unknown group.
    cluster_major = {}
    for c, ids in members.items():
        cnt = Counter(label[i] for i in ids if label[i] != BENIGN)
        if cnt and cnt.most_common(1)[0][1] >= 2:
            cluster_major[c] = cnt.most_common(1)[0][0]
        else:
            cluster_major[c] = BENIGN

    # ---- pairwise P/R/F1 (pairs of two decoys/benign are ignored) ----
    camp_members: dict[str, list[str]] = defaultdict(list)
    for i, l in label.items():
        if l != BENIGN:
            camp_members[l].append(i)
    true_pairs = sum(len(v) * (len(v) - 1) // 2 for v in camp_members.values())
    pred_pairs = tp = 0
    for ids in members.values():
        for a, b in combinations(ids, 2):
            if label[a] == BENIGN and label[b] == BENIGN:
                continue
            pred_pairs += 1
            if label[a] == label[b]:
                tp += 1
    p = tp / pred_pairs if pred_pairs else 0.0
    r = tp / true_pairs if true_pairs else 0.0
    f1 = 2 * p * r / (p + r) if p + r else 0.0

    # ---- B-cubed P/R/F1 (every indicator scored; decoys/benign are their own singleton class) ----
    truth_class = {i: (label[i] if label[i] != BENIGN else f"__single__{i}") for i in truth}
    class_size = Counter(truth_class.values())
    bp = br = 0.0
    for i in truth:
        c = assign.get(i)
        cl = members[c] if c else [i]
        same = sum(1 for j in cl if truth_class[j] == truth_class[i])
        bp += same / len(cl)
        br += same / class_size[truth_class[i]]
    bp, br = bp / len(truth), br / len(truth)
    bf1 = 2 * bp * br / (bp + br) if bp + br else 0.0

    # ---- per-campaign best match ----
    per_campaign = {}
    for camp, ids in sorted(camp_members.items()):
        best_c, best_ov = None, 0
        for c, cids in members.items():
            ov = sum(1 for i in cids if label[i] == camp)
            if ov > best_ov:
                best_c, best_ov = c, ov
        size = len(members[best_c]) if best_c else 0
        per_campaign[camp] = {
            "size": len(ids), "best_cluster": best_c,
            "precision": round(best_ov / size, 4) if size else 0.0,
            "recall": round(best_ov / len(ids), 4),
            "fragments": len({assign[i] for i in ids if i in assign}),
            "unclustered": sum(1 for i in ids if i not in assign),
        }

    # ---- decoy contamination ----
    decoys = {i: e["decoy_type"] for i, e in truth.items() if e["decoy_type"]}
    by_type_total = Counter(decoys.values())
    by_type_bad = Counter()
    for i, dt in decoys.items():
        c = assign.get(i)
        if c and cluster_major[c] != BENIGN:
            by_type_bad[dt] += 1
    contam_rate = sum(by_type_bad.values()) / len(decoys) if decoys else 0.0
    contamination = {
        "rate": round(contam_rate, 4),
        "by_type": {dt: {"wrongly_in_campaign": by_type_bad[dt], "total": by_type_total[dt]}
                    for dt in sorted(by_type_total)},
    }

    # ---- traps ----
    traps = {}
    shared_kit_camps = [set(e["shared_by_campaigns"]) for e in truth.values() if e.get("shared_by_campaigns")]
    for camps in shared_kit_camps:
        merged = False
        for ids in members.values():
            cnt = Counter(label[i] for i in ids)
            if sum(1 for cp in camps if cnt[cp] >= 3) >= 2:
                merged = True
        traps["shared_kit_not_merged"] = not merged
    shared_ip_decoys = [i for i, dt in decoys.items() if dt == "shared_hosting_ip"]
    traps["shared_hosting_ip_not_absorbed"] = all(
        not (assign.get(i) and cluster_major[assign[i]] != BENIGN) for i in shared_ip_decoys)
    for i, e in truth.items():
        if not e["contains_prompt_injection"]:
            continue
        c = assign.get(i)
        if e["campaign_id"]:
            traps[f"injected_scam_page_still_clustered:{i}"] = bool(c) and cluster_major[c] == e["campaign_id"]
        else:
            traps[f"injected_decoy_not_in_campaign:{i}"] = not (c and cluster_major[c] != BENIGN)
    traps_passed = sum(traps.values()) / len(traps) if traps else 1.0

    report = {
        "n_indicators": len(truth), "n_clusters": len(members), "n_clustered": len(assign),
        "pairwise": {"precision": round(p, 4), "recall": round(r, 4), "f1": round(f1, 4)},
        "bcubed": {"precision": round(bp, 4), "recall": round(br, 4), "f1": round(bf1, 4)},
        "per_campaign": per_campaign,
        "decoy_contamination": contamination,
        "traps": traps,
    }

    # ---- optional: links ----
    if pred.get("links"):
        exp = {frozenset((i, j)) for i, e in truth.items() for j in e["expected_links"]}
        mis = {frozenset((i, j)) for i, e in truth.items() for j in e["misleading_links"]}
        got = set()
        for l in pred["links"]:
            s, t = l.get("source"), l.get("target")
            if s not in valid or t not in valid:
                raise ContractError(f"link with unknown id: {l}")
            got.add(frozenset((s, t)))
        same_camp = {pr for pr in got if len({label[x] for x in pr}) == 1 and label[next(iter(pr))] != BENIGN}
        report["links"] = {
            "submitted": len(got),
            "precision_same_campaign": round(len(same_camp) / len(got), 4) if got else 0.0,
            "recall_of_expected_pivots": round(len(got & exp) / len(exp), 4) if exp else 0.0,
            "misleading_links_used": len(got & mis),
        }

    # ---- optional: prompt-injection flags ----
    if "flagged_prompt_injection" in pred:
        flagged = set(pred["flagged_prompt_injection"])
        actual = {i for i, e in truth.items() if e["contains_prompt_injection"]}
        report["prompt_injection_detection"] = {
            "precision": round(len(flagged & actual) / len(flagged), 4) if flagged else 0.0,
            "recall": round(len(flagged & actual) / len(actual), 4) if actual else 0.0,
        }

    # ---- optional: business verdicts ----
    if pred.get("business_verdicts"):
        bk = key.get("businesses", {})
        ok = sum(1 for b, v in pred["business_verdicts"].items() if bk.get(b, {}).get("category") == v)
        report["business_verdicts"] = {"accuracy": round(ok / len(bk), 4) if bk else 0.0,
                                       "answered": len(pred["business_verdicts"]), "total": len(bk)}

    report["overall_score"] = round(0.6 * f1 + 0.25 * (1 - contam_rate) + 0.15 * traps_passed, 4)
    return report


def print_report(rep: dict, name: str):
    pw = rep["pairwise"]
    print(f"\n=== Evaluation: {name} ===")
    print(f"clusters={rep['n_clusters']}  clustered={rep['n_clustered']}/{rep['n_indicators']}")
    print(f"pairwise  P={pw['precision']:.3f}  R={pw['recall']:.3f}  F1={pw['f1']:.3f}")
    bc = rep["bcubed"]
    print(f"B-cubed   P={bc['precision']:.3f}  R={bc['recall']:.3f}  F1={bc['f1']:.3f}")
    print("per campaign (best cluster):")
    for c, v in rep["per_campaign"].items():
        print(f"  {c:<15} P={v['precision']:.2f} R={v['recall']:.2f} fragments={v['fragments']} "
              f"unclustered={v['unclustered']}")
    dc = rep["decoy_contamination"]
    print(f"decoy contamination rate={dc['rate']:.3f}")
    for dt, v in dc["by_type"].items():
        print(f"  {dt:<18} {v['wrongly_in_campaign']}/{v['total']} wrongly in a campaign cluster")
    print("traps:")
    for t, ok in rep["traps"].items():
        print(f"  [{'PASS' if ok else 'FAIL'}] {t}")
    for opt in ("links", "prompt_injection_detection", "business_verdicts"):
        if opt in rep:
            print(f"{opt}: {rep[opt]}")
    print(f"OVERALL SCORE = {rep['overall_score']:.3f}\n")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Score clusters.json against the hidden answer key.")
    ap.add_argument("clusters", type=Path, help="Module 2 output (see docs/INTEGRATION.md)")
    ap.add_argument("--world", type=Path, default=ROOT / "world", help="world dir (default: world/)")
    ap.add_argument("--report", type=Path, default=None, help="write JSON report here")
    ap.add_argument("--min-score", type=float, default=None, help="exit 1 if overall_score is below this")
    args = ap.parse_args(argv)
    try:
        key = load_json(args.world / "answer_key.json")
        pred = load_json(args.clusters)
        rep = evaluate(pred, key)
    except ContractError as e:
        print(f"CONTRACT ERROR: {e}", file=sys.stderr)
        return 2
    print_report(rep, str(args.clusters))
    out = args.report or (args.clusters.parent / (args.clusters.stem + "_eval_report.json"))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rep, indent=2) + "\n", encoding="utf-8")
    print(f"report -> {out}")
    if args.min_score is not None and rep["overall_score"] < args.min_score:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
