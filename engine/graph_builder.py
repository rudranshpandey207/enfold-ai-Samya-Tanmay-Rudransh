"""Weighted infrastructure graph builder for Module 2.

Builds a NetworkX Graph where nodes are indicators and edges represent shared
infrastructure attributes weighted by signal strength and combined via noisy-OR.
"""
from __future__ import annotations

import math
from collections import defaultdict
from typing import Any

import networkx as nx

ATTRIBUTE_WEIGHTS: dict[str, float] = {
    "upi_id": 0.95,
    "phone": 0.90,
    "tracker_id": 0.85,
    "cert_hash": 0.80,
    "kit_hash": 0.55,
    "ip": 0.20,
}

TYPE_TO_ATTR: dict[str, str] = {
    "ip": "ip",
    "cert_hash": "cert_hash",
    "tracker_id": "tracker_id",
    "kit_hash": "kit_hash",
    "upi": "upi_id",
    "phone": "phone",
}

HUB_THRESHOLD = 25
HUB_WEIGHT_CAP = 0.20


def _extract_attr_pairs(record: dict[str, Any]) -> list[tuple[str, str]]:
    """Return (attr_key, attr_value) pairs for a single indicator."""
    pairs: dict[str, str] = {}
    attrs = record.get("attributes") or {}
    for key in ATTRIBUTE_WEIGHTS:
        val = attrs.get(key)
        if val:
            pairs[key] = str(val)
    ind_type = record.get("type")
    if ind_type in TYPE_TO_ATTR and record.get("value"):
        pairs.setdefault(TYPE_TO_ATTR[ind_type], str(record["value"]))
    return list(pairs.items())


def _noisy_or(weights: list[float]) -> float:
    prod = 1.0
    for w in weights:
        prod *= 1.0 - w
    return round(1.0 - prod, 6)


def _add_or_update_edge(
    graph: nx.Graph,
    u: str,
    v: str,
    attr_key: str,
    attr_val: str,
    weight: float,
    is_hub: bool,
) -> None:
    ref = f"{attr_key}:{attr_val}"
    if graph.has_edge(u, v):
        data = graph[u][v]
        shared: dict[str, dict[str, Any]] = data.setdefault("_shared", {})
        if ref in shared:
            return
        shared[ref] = {"attr_key": attr_key, "attr_val": attr_val, "weight": weight, "is_hub": is_hub}
    else:
        shared = {ref: {"attr_key": attr_key, "attr_val": attr_val, "weight": weight, "is_hub": is_hub}}
        graph.add_edge(u, v, _shared=shared)

    items = list(shared.values())
    # Primary relation = highest-weight shared attribute
    primary = max(items, key=lambda x: x["weight"])
    conf = _noisy_or([x["weight"] for x in items])
    reasons = [
        f"Both share {x['attr_key']} {x['attr_val']}" + (" (hub, capped)" if x["is_hub"] else "")
        for x in items
    ]
    graph[u][v].update(
        {
            "relation": f"shared_{primary['attr_key']}",
            "confidence": conf,
            "reason": "; ".join(reasons),
            "evidence_refs": list(shared.keys()),
            "is_weak": conf <= 0.25,
        }
    )


def build_graph(indicators: list[dict[str, Any]]) -> nx.Graph:
    """Build a weighted indicator graph using an inverted index."""
    graph = nx.Graph()
    inverted: dict[tuple[str, str], list[str]] = defaultdict(list)

    for rec in indicators:
        ind_id = rec["id"]
        graph.add_node(ind_id, **rec)
        for key, val in _extract_attr_pairs(rec):
            inverted[(key, val)].append(ind_id)

    graph.graph["inverted_index"] = inverted

    for (attr_key, attr_val), node_ids in inverted.items():
        if len(node_ids) < 2:
            continue
        is_hub = len(node_ids) > HUB_THRESHOLD
        base_w = ATTRIBUTE_WEIGHTS[attr_key]
        weight = min(base_w, HUB_WEIGHT_CAP) if is_hub else base_w
        if attr_key == "ip":
            weight = min(weight, 0.25)

        for i in range(len(node_ids)):
            u = node_ids[i]
            for j in range(i + 1, len(node_ids)):
                v = node_ids[j]
                if u != v:
                    _add_or_update_edge(graph, u, v, attr_key, attr_val, weight, is_hub)

    return graph


def add_indicators(graph: nx.Graph, new_records: list[dict[str, Any]]) -> nx.Graph:
    """Incrementally ingest new indicators into an existing graph without full rebuild."""
    inverted: dict[tuple[str, str], list[str]] = graph.graph.setdefault("inverted_index", defaultdict(list))

    for rec in new_records:
        ind_id = rec["id"]
        if ind_id in graph:
            continue
        graph.add_node(ind_id, **rec)
        for attr_key, attr_val in _extract_attr_pairs(rec):
            bucket = inverted[(attr_key, attr_val)]
            bucket.append(ind_id)
            if len(bucket) < 2:
                continue
            is_hub = len(bucket) > HUB_THRESHOLD
            base_w = ATTRIBUTE_WEIGHTS[attr_key]
            weight = min(base_w, HUB_WEIGHT_CAP) if is_hub else base_w
            if attr_key == "ip":
                weight = min(weight, 0.25)

            for other_id in bucket[:-1]:
                if other_id != ind_id:
                    _add_or_update_edge(graph, other_id, ind_id, attr_key, attr_val, weight, is_hub)

    return graph
