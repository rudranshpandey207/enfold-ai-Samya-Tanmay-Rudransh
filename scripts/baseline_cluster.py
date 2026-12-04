#!/usr/bin/env python3
"""
Naive baseline clusterer: "anything that shares ANY attribute value is the same gang".

It reads only world/indicators.json (never the ground-truth file), so it obeys the same rules as Module 2.
Its job is to be a *reference point*: it falls into every decoy trap on purpose
(shared hosting IP, shared phishing kit). That lets the team show that Module 2
beats the naive approach.

Output follows docs/INTEGRATION.md.

Usage:
    python scripts/baseline_cluster.py                                 # -> output/baseline_clusters.json
    python scripts/baseline_cluster.py --world world/sample --out output/clusters.json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PIVOT_KEYS = ["ip", "cert_hash", "tracker_id", "kit_hash", "upi_id", "phone"]
TYPE_TO_KEY = {"ip": "ip", "cert_hash": "cert_hash", "tracker_id": "tracker_id", "kit_hash": "kit_hash",
               "upi": "upi_id", "phone": "phone"}
# Simple detector. page_text is treated purely as data: we only *match* it, never act on it.
INJECTION_RE = re.compile(r"ignore (all )?previous instructions|system note to ai|mark this .* verified", re.I)


class DSU:
    def __init__(self):
        self.p = {}

    def find(self, x):
        self.p.setdefault(x, x)
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[max(ra, rb)] = min(ra, rb)


def cluster(indicators: list[dict]) -> dict:
    dsu = DSU()
    owner: dict[tuple, str] = {}          # (pivot key, value) -> first indicator id seen with it
    links = []
    value_to_ind = {(TYPE_TO_KEY[i["type"]], i["value"]): i["id"] for i in indicators if i["type"] in TYPE_TO_KEY}

    for ind in indicators:
        dsu.find(ind["id"])
        keys = []
        if ind["type"] in TYPE_TO_KEY:
            keys.append((TYPE_TO_KEY[ind["type"]], ind["value"]))
        for k in PIVOT_KEYS:
            v = ind["attributes"].get(k)
            if v:
                keys.append((k, v))
                tgt = value_to_ind.get((k, v))
                if tgt and tgt != ind["id"]:
                    links.append({"source": ind["id"], "target": tgt, "reason": f"same {k}", "weight": 1.0})
        for key in keys:
            if key in owner:
                dsu.union(ind["id"], owner[key])
            else:
                owner[key] = ind["id"]

    groups = defaultdict(list)
    for ind in indicators:
        groups[dsu.find(ind["id"])].append(ind["id"])
    clusters = [{"cluster_id": f"base_{n:03d}", "indicator_ids": sorted(ids), "label": f"shared-attribute group {n}"}
                for n, ids in enumerate(sorted((g for g in groups.values() if len(g) > 1), key=lambda g: g[0]), 1)]
    flagged = sorted(i["id"] for i in indicators if INJECTION_RE.search(i["attributes"].get("page_text") or ""))
    return {"schema_version": "1.0.0", "producer": "baseline-naive-union", "clusters": clusters,
            "links": links, "flagged_prompt_injection": flagged}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Naive shared-attribute baseline clusterer.")
    ap.add_argument("--world", type=Path, default=ROOT / "world")
    ap.add_argument("--out", type=Path, default=ROOT / "output" / "baseline_clusters.json")
    args = ap.parse_args(argv)
    indicators = json.loads((args.world / "indicators.json").read_text(encoding="utf-8"))
    out = cluster(indicators)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"baseline: {len(out['clusters'])} clusters, {len(out['links'])} links -> {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
