"""Part B: Campaign clustering for Module 2."""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

import networkx as nx

from engine.graph_builder import build_graph
from engine.loader import load_indicators

STRONG_NON_KIT_KEYS = {"upi_id", "phone", "tracker_id", "cert_hash"}
INJECTION_RE = re.compile(r"ignore (all )?previous instructions|system note to ai|mark this .* verified", re.I)

SCAM_KEYWORDS: list[tuple[str, str]] = [
    ("challan", "E-Challan Likely Impersonation"),
    ("kyc", "Bank KYC Likely Impersonation"),
    ("courier", "Courier Parcel Likely Impersonation"),
    ("parcel", "Courier Parcel Likely Impersonation"),
    ("loan", "Instant Loan Unverified"),
    ("task", "Task Job / Advisory Likely Impersonation"),
    ("sebi", "Task Job / Advisory Likely Impersonation"),
]


def _infer_scam_type(nodes_data: list[dict[str, Any]]) -> str:
    text_blob = " ".join(
        str((d.get("attributes") or {}).get("page_text") or "")
        + " "
        + str((d.get("attributes") or {}).get("kit_hash") or "")
        + " "
        + str(d.get("value") or "")
        for d in nodes_data
    ).lower()
    for kw, label in SCAM_KEYWORDS:
        if kw in text_blob:
            return label
    return "Unverified Infrastructure Cluster"


def _core_fingerprints(nodes_data: list[dict[str, Any]]) -> dict[str, list[str]]:
    fps: dict[str, Counter[str]] = {k: Counter() for k in ("upi_id", "phone", "tracker_id", "cert_hash", "kit_hash")}
    for d in nodes_data:
        attrs = d.get("attributes") or {}
        for k in fps:
            val = attrs.get(k)
            if val:
                fps[k][str(val)] += 1
    return {k: [v for v, _ in cnt.most_common(3)] for k, cnt in fps.items() if cnt}


def cluster_campaigns(
    indicators: list[dict[str, Any]] | None = None,
    graph: nx.Graph | None = None,
    world: Any = None,
) -> dict[str, Any]:
    """Cluster indicators into campaigns, dropping weak and uncorroborated kit edges."""
    if graph is None:
        if indicators is None:
            if world is not None and hasattr(world, "indicators"):
                indicators = list(world.indicators.values()) if isinstance(world.indicators, dict) else list(world.indicators)
            else:
                indicators = load_indicators()
        graph = build_graph(indicators)

    # Build filtered graph: drop weak edges and uncorroborated kit_hash-only edges
    clean = nx.Graph()
    for nid, data in graph.nodes(data=True):
        clean.add_node(nid, **data)

    kept_links: list[dict[str, Any]] = []
    for u, v, edata in graph.edges(data=True):
        if float(edata.get("confidence", 0.0)) <= 0.25:
            continue
        shared = edata.get("_shared") or {}
        has_non_kit_strong = any(item.get("attr_key") in STRONG_NON_KIT_KEYS for item in shared.values())
        if not has_non_kit_strong:
            continue
        clean.add_edge(u, v, **edata)
        kept_links.append(
            {
                "source": u,
                "target": v,
                "reason": edata.get("reason", ""),
                "weight": edata.get("confidence", 0.0),
            }
        )

    clusters: list[dict[str, Any]] = []
    comps = sorted((sorted(c) for c in nx.connected_components(clean) if len(c) > 1), key=lambda c: c[0])

    for idx, comp_ids in enumerate(comps, 1):
        nodes_data = [clean.nodes[nid] for nid in comp_ids]
        scam_type = _infer_scam_type(nodes_data)
        fps = _core_fingerprints(nodes_data)
        times_first = [d.get("first_seen") for d in nodes_data if d.get("first_seen")]
        times_last = [d.get("last_seen") for d in nodes_data if d.get("last_seen")]
        sub = clean.subgraph(comp_ids)
        edge_confs = [float(d.get("confidence", 0.0)) for _, _, d in sub.edges(data=True)]
        avg_conf = round(sum(edge_confs) / len(edge_confs), 4) if edge_confs else 0.0

        fp_summary = ", ".join(f"{k}={vals[0]}" for k, vals in fps.items() if vals)
        cid = f"camp_{idx:03d}"
        clusters.append(
            {
                "cluster_id": cid,
                "campaign_id": cid,
                "scam_type": scam_type,
                "label": scam_type,
                "indicator_ids": comp_ids,
                "core_fingerprints": fps,
                "first_seen": min(times_first) if times_first else None,
                "last_seen": max(times_last) if times_last else None,
                "indicator_count": len(comp_ids),
                "confidence": avg_conf,
                "why_grouped": f"Grouped {len(comp_ids)} indicators via strong corroborated clues ({fp_summary}).",
            }
        )

    flagged = sorted(
        nid
        for nid, data in clean.nodes(data=True)
        if INJECTION_RE.search(str((data.get("attributes") or {}).get("page_text") or ""))
    )

    return {
        "schema_version": "1.0.0",
        "producer": "module2-engine",
        "clusters": clusters,
        "links": kept_links,
        "flagged_prompt_injection": flagged,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Cluster scam indicators into campaigns.")
    ap.add_argument("--world", type=Path, default=None, help="World directory containing indicators.json")
    ap.add_argument("--out", type=Path, default=Path("engine/output/clusters.json"), help="Output clusters JSON path")
    args = ap.parse_args(argv)

    ind_path = (args.world / "indicators.json") if args.world else None
    indicators = load_indicators(ind_path)
    result = cluster_campaigns(indicators=indicators)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"[clustering] wrote {len(result['clusters'])} clusters -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
