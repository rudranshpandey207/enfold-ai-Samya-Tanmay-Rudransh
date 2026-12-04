#!/usr/bin/env python3
"""
Bridge: Module 3's engine adapter (real Module 2 if importable, else Module 3's mock) -> output/clusters.json.

Module 3 talks to Module 2 through Python functions (app/engine_adapter.py);
the pipeline and evaluator talk through the clusters.json file (docs/INTEGRATION.md).
This script connects the two, so the team can score whatever engine the app is actually using:

    python scripts/run_pipeline.py --cluster-cmd "python scripts/engine_to_clusters.py"
    python scripts/engine_to_clusters.py --world world/sample --out output/clusters.json

If an indicator appears in two campaigns, it is kept in the first (largest) one and reported,
because the contract allows each indicator in at most one cluster.
Uses only public world files - never the ground truth.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def campaigns_to_clusters(campaigns: list[dict]) -> tuple[list[dict], list[str]]:
    """Largest campaign first; an id already used by an earlier campaign is dropped (contract: one cluster per id)."""
    seen, clusters, dupes = set(), [], []
    for n, c in enumerate(sorted(campaigns, key=lambda c: -len(c["indicator_ids"])), 1):
        ids = []
        for i in c["indicator_ids"]:
            if i in seen:
                dupes.append(i)
            elif i not in ids:
                ids.append(i)
        seen.update(ids)
        if ids:
            clusters.append({"cluster_id": str(c.get("campaign_id") or f"c{n}"), "indicator_ids": ids,
                             "label": str(c.get("label", ""))})
    return clusters, dupes


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Export the app engine's campaigns as clusters.json")
    ap.add_argument("--world", type=Path, default=ROOT / "world")
    ap.add_argument("--out", type=Path, default=ROOT / "output" / "clusters.json")
    args = ap.parse_args(argv)
    try:
        from app.engine_adapter import Engine
        from app.world import World, find_injections
    except ImportError as e:
        print(f"Module 3 (app/) not importable: {e}", file=sys.stderr)
        return 2

    world = World.load(args.world)
    engine = Engine(world)
    clusters, dupes = campaigns_to_clusters(engine.campaigns())
    flagged = sorted(d["id"] for d in world.domains() if find_injections(d["attributes"].get("page_text")))
    out = {"schema_version": "1.0.0", "producer": f"app-engine ({engine.campaign_source})",
           "clusters": clusters, "flagged_prompt_injection": flagged}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"engine={engine.campaign_source}  clusters={len(clusters)}  "
          f"overlaps_resolved={len(dupes)} {sorted(set(dupes))}  -> {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
